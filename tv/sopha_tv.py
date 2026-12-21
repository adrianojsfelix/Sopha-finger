"""
Sopha Finger para Smart TV
==========================

Lê o vídeo de uma câmera de vigilância (ex.: Yoosee) pela rede, detecta quando a
criança põe o dedo na boca e pausa o YouTube da Smart TV. Quando o dedo sai, o
vídeo volta a tocar.

O controle da TV usa o mesmo recurso do "Vincular com código de TV" do app do
YouTube (o que o celular usa para mandar vídeos para a TV).

Uso:
    python sopha_tv.py configurar   # passo a passo: câmera + TV
    python sopha_tv.py camera       # só configurar a câmera
    python sopha_tv.py tv           # só vincular a TV
    python sopha_tv.py calibrar     # abre uma janela com a imagem da câmera e os pontos detectados
    python sopha_tv.py              # roda normalmente
"""

from __future__ import annotations

import os

os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")      # esconde avisos técnicos do OpenCV
os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "-8")   # e do FFmpeg

import asyncio
import csv
import ipaddress
import json
import logging
import math
import socket
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

HERE = Path(__file__).resolve().parent
CONFIG_FILE = HERE / "config.json"
HISTORY_FILE = HERE / "historico.csv"
MODELS_DIR = HERE / "modelos"
MODELS = {
    "pose": ("pose_landmarker_full.task",
             "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task"),
    "hand": ("hand_landmarker.task",
             "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"),
}

DEFAULT_CONFIG = {
    "camera_url": "",
    # Como o vídeo chega da câmera: "udp" (a Yoosee só aceita esse) ou "tcp".
    "rtsp_transport": "udp",
    # Distância máxima dedo → boca, em "larguras de rosto". Menor = só quando bem dentro.
    "sensibilidade": 0.30,
    # Segundos com o dedo na boca até pausar.
    "tempo_para_pausar": 0.25,
    # Segundos com o dedo fora até voltar a tocar.
    "tempo_para_voltar": 1.0,
    "voltar_sozinho": True,
    "bip_no_computador": False,
    "deteccoes_por_segundo": 15,
    "tv": None,
}

log = logging.getLogger("sopha")


# --------------------------------------------------------------------------- config

def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_FILE.exists():
        saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        # Quem tinha os tempos padrão antigos (mais lentos) passa para os novos.
        for key, old in (("tempo_para_pausar", 0.5), ("tempo_para_voltar", 2.0), ("deteccoes_por_segundo", 10)):
            if saved.get(key) == old:
                saved[key] = DEFAULT_CONFIG[key]
        cfg.update(saved)
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def ensure_models() -> None:
    MODELS_DIR.mkdir(exist_ok=True)
    for name, url in MODELS.values():
        path = MODELS_DIR / name
        if path.exists() and path.stat().st_size > 0:
            continue
        print(f"Baixando o detector ({name})… só na primeira vez.")
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(path)


# --------------------------------------------------------------------------- câmera

class _AvCapture:
    """Lê a câmera com o PyAV (FFmpeg), passando as opções direto para ele.

    - allowed_media_types=video: abre só o vídeo. A Yoosee responde ao pedido do
      áudio de um jeito que o FFmpeg recusa ("Nonmatching transport in server reply").
    - rtsp_transport: a Yoosee só manda o vídeo por UDP.
    """

    last_error = ""

    def __init__(self, url: str, transport: str, timeout: float = 8.0):
        import av

        self._frames = None
        self.container = None
        options = {"allowed_media_types": "video", "fflags": "nobuffer", "flags": "low_delay",
                   "max_delay": "100000", "analyzeduration": "1000000", "probesize": "500000"}
        if url.lower().startswith("rtsp://"):
            options["rtsp_transport"] = transport
        try:
            self.container = av.open(url, options=options, timeout=(timeout, 5.0))
            stream = self.container.streams.video[0]
            stream.thread_type = "AUTO"
            self._frames = self.container.decode(stream)
            _AvCapture.last_error = ""
        except Exception as e:
            _AvCapture.last_error = str(e).split(":")[0] if str(e) else type(e).__name__
            self.release()

    def isOpened(self) -> bool:
        return self._frames is not None

    def read(self):
        if self._frames is None:
            return False, None
        try:
            return True, next(self._frames)
        except Exception as e:
            _AvCapture.last_error = str(e) or type(e).__name__
            self._frames = None
            return False, None

    def release(self) -> None:
        if self.container is not None:
            try:
                self.container.close()
            except Exception:
                pass
        self.container, self._frames = None, None


def to_bgr(frame, max_width: int = 1280):
    """Converte um quadro do PyAV para imagem do OpenCV, já reduzindo se for grande."""
    if frame is None or not hasattr(frame, "reformat"):
        return frame
    if frame.width > max_width:
        h = int(frame.height * max_width / frame.width) // 2 * 2
        return frame.reformat(width=max_width, height=h, format="bgr24").to_ndarray()
    return frame.to_ndarray(format="bgr24")


def open_capture(url: str, transport: str = "udp", timeout: float = 8.0) -> _AvCapture:
    return _AvCapture(url, transport, timeout)


class Camera:
    """Lê a câmera numa thread e guarda só o quadro mais recente (sem atraso acumulado)."""

    def __init__(self, url: str, transport: str = "udp"):
        self.url = url
        self.transport = transport
        self.frame = None
        self.frame_time = 0.0
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.ok = False
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        while not self.stop.is_set():
            cap = open_capture(self.url, self.transport)
            if not cap.isOpened():
                self.ok = False
                log.warning("Não consegui abrir a câmera. Tentando de novo em 5 s…")
                time.sleep(5)
                continue
            log.info("Câmera conectada.")
            fails = 0
            while not self.stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    fails += 1
                    if fails > 25 or not cap.isOpened():
                        break
                    time.sleep(0.04)
                    continue
                fails = 0
                self.ok = True
                with self.lock:
                    self.frame, self.frame_time = frame, time.time()
            cap.release()
            self.ok = False
            if not self.stop.is_set():
                log.warning("Perdi a imagem da câmera. Reconectando…")
                time.sleep(2)

    def latest(self, skip_time: float | None = None):
        """Quadro mais recente. Se for o mesmo de skip_time, devolve None (não converte à toa)."""
        with self.lock:
            frame, t = self.frame, self.frame_time
        if frame is None or t == skip_time:
            return None, t
        return to_bgr(frame), t

    def close(self) -> None:
        self.stop.set()


def grab_one_frame(url: str, timeout: float = 12.0, transport: str = "udp"):
    cap = open_capture(url, transport, timeout)
    t0 = time.time()
    try:
        while time.time() - t0 < timeout and cap.isOpened():
            ok, frame = cap.read()
            if ok:
                return to_bgr(frame, 4096)
        return None
    finally:
        cap.release()


# --------------------------------------------------------------------------- detecção

# Pose (corpo inteiro): funciona bem de longe, como numa câmera de sala.
P_NOSE, P_EAR_L, P_EAR_R, P_MOUTH_L, P_MOUTH_R, P_SH_L, P_SH_R = 0, 7, 8, 9, 10, 11, 12
# Mão: pontas dos dedos e a junta logo abaixo (ajuda quando o polegar está dentro da boca).
FINGER_POINTS = [3, 4, 7, 8, 11, 12, 15, 16, 19, 20]


@dataclass
class Detection:
    mouth: tuple[float, float] | None = None
    scale: float = 0.0            # largura aproximada do rosto, em pixels
    person: bool = False
    fingers: list[tuple[float, float]] = field(default_factory=list)
    crop: tuple[int, int, int, int] | None = None
    best: float = math.inf        # menor distância dedo→boca, em larguras de rosto
    near: bool = False


def _dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


class Detector:
    def __init__(self):
        ensure_models()
        self.pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODELS_DIR / MODELS["pose"][0])),
            running_mode=vision.RunningMode.VIDEO, num_poses=1,
            min_pose_detection_confidence=0.4, min_pose_presence_confidence=0.4,
            min_tracking_confidence=0.4,
        ))
        # A mão é procurada num recorte ampliado em volta do rosto: de longe a mão é
        # pequena demais para o detector achar na imagem inteira.
        self.hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODELS_DIR / MODELS["hand"][0])),
            running_mode=vision.RunningMode.IMAGE, num_hands=2,
            min_hand_detection_confidence=0.35, min_hand_presence_confidence=0.35,
        ))
        self.last_mouth = None  # (mouth, scale, time)
        self.t_ms = 0

    def process(self, frame_bgr, threshold: float) -> Detection:
        H, W = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        self.t_ms = max(self.t_ms + 1, int(time.monotonic() * 1000))
        det = Detection()

        pose = self.pose.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), self.t_ms)
        now = time.monotonic()
        if pose.pose_landmarks:
            lm = pose.pose_landmarks[0]
            px = lambda i: (lm[i].x * W, lm[i].y * H)
            if lm[P_NOSE].visibility > 0.4:
                det.person = True
                ml, mr = px(P_MOUTH_L), px(P_MOUTH_R)
                det.mouth = ((ml[0] + mr[0]) / 2, (ml[1] + mr[1]) / 2)
                det.scale = max(
                    _dist(px(P_EAR_L), px(P_EAR_R)),
                    _dist(ml, mr) * 2.6,
                    _dist(px(P_SH_L), px(P_SH_R)) * 0.42,
                    12.0,
                )
                self.last_mouth = (det.mouth, det.scale, now)
        if det.mouth is None and self.last_mouth and now - self.last_mouth[2] < 2.0:
            det.mouth, det.scale, _ = self.last_mouth

        # Recorte em volta da boca (ou a imagem inteira se não achou ninguém).
        if det.mouth:
            side = int(min(max(det.scale * 5.0, 96), max(W, H)))
            x0 = int(min(max(det.mouth[0] - side / 2, 0), max(W - side, 0)))
            y0 = int(min(max(det.mouth[1] - side * 0.45, 0), max(H - side, 0)))
            x1, y1 = min(x0 + side, W), min(y0 + side, H)
        else:
            x0, y0, x1, y1 = 0, 0, W, H
        det.crop = (x0, y0, x1, y1)
        crop = rgb[y0:y1, x0:x1]
        cw, ch = crop.shape[1], crop.shape[0]
        k = 1.0
        if max(cw, ch) < 384:
            k = 384 / max(cw, ch)
            crop = cv2.resize(crop, (int(cw * k), int(ch * k)), interpolation=cv2.INTER_CUBIC)
        crop = crop.copy()  # contíguo na memória
        hands = self.hands.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop))
        for hl in hands.hand_landmarks or []:
            for i in FINGER_POINTS:
                det.fingers.append((x0 + hl[i].x * crop.shape[1] / k, y0 + hl[i].y * crop.shape[0] / k))

        if det.mouth and det.fingers:
            det.best = min(_dist(f, det.mouth) for f in det.fingers) / det.scale
        det.near = det.best < threshold
        return det


def draw(frame, det: Detection, threshold: float, status: str):
    out = frame.copy()
    if det.crop:
        x0, y0, x1, y1 = det.crop
        cv2.rectangle(out, (x0, y0), (x1, y1), (120, 120, 120), 1)
    if det.mouth:
        color = (80, 80, 255) if det.near else (100, 220, 100) if det.person else (40, 190, 250)
        c = (int(det.mouth[0]), int(det.mouth[1]))
        cv2.circle(out, c, max(int(threshold * det.scale), 2), color, 2)
    for f in det.fingers:
        cv2.circle(out, (int(f[0]), int(f[1])), 3, (180, 140, 255), -1)
    cv2.rectangle(out, (0, 0), (out.shape[1], 34), (0, 0, 0), -1)
    txt = status + (f"   dist={det.best:.2f}" if det.best < 9 else "")
    cv2.putText(out, txt, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return out


# --------------------------------------------------------------------------- TV (YouTube)

class TV:
    """Conversa com o app do YouTube da TV e reconecta sozinho se cair."""

    def __init__(self, auth: dict):
        from pyytlounge import EventListener, State, YtLoungeApi

        self._State, self._Api = State, YtLoungeApi
        self.auth = auth
        self.api = None
        self.state = None
        self.connected = asyncio.Event()

        outer = self

        class Listener(EventListener):
            async def playback_state_changed(self, event):
                outer.state = event.state

            async def now_playing_changed(self, event):
                outer.state = event.state

            async def disconnected(self, event):
                outer.connected.clear()

        self.listener = Listener()

    @property
    def paused(self) -> bool:
        return self.state == self._State.Paused

    @property
    def state_name(self) -> str:
        names = {"Playing": "tocando", "Paused": "pausado", "Stopped": "parado", "Buffering": "carregando",
                 "Starting": "carregando", "Advertisement": "anúncio", "Cued": "pronto"}
        return names.get(getattr(self.state, "name", ""), "desconhecido")

    @property
    def playing(self) -> bool:
        S = self._State
        return self.state in (S.Playing, S.Starting, S.Buffering)

    async def run(self) -> None:
        while True:
            try:
                async with self._Api("Sopha Finger", self.listener, logger=logging.getLogger("pyytlounge")) as api:
                    api.load_auth_state(self.auth)
                    if not api.linked():
                        await api.refresh_auth()
                    if not await api.connect():
                        await api.refresh_auth()
                        if not await api.connect():
                            raise RuntimeError("a TV não respondeu")
                    self.auth = api.store_auth_state()
                    self.api = api
                    self.connected.set()
                    log.info("Conectado ao YouTube da TV (%s).", api.screen_name or "TV")
                    sub = asyncio.create_task(api.subscribe())
                    await asyncio.sleep(1)
                    await api.get_now_playing()
                    await sub
            except asyncio.CancelledError:
                raise
            except Exception as e:  # TV desligada, Wi-Fi caiu etc.
                log.info("TV indisponível (%s). Tentando de novo em 10 s…", e or type(e).__name__)
            self.connected.clear()
            self.api = None
            await asyncio.sleep(10)

    async def pause(self) -> bool:
        if self.api and self.connected.is_set():
            try:
                t0 = time.monotonic()
                ok = await self.api.pause()
                if not ok:
                    log.warning("A TV não aceitou o comando de pausar.")
                else:
                    log.info("   (pausa enviada à TV em %.1f s)", time.monotonic() - t0)
                return ok
            except Exception as e:
                log.warning("Falha ao pausar: %s", e)
        return False

    async def play(self) -> bool:
        if self.api and self.connected.is_set():
            try:
                return await self.api.play()
            except Exception as e:
                log.warning("Falha ao dar play: %s", e)
        return False


# --------------------------------------------------------------------------- lógica principal

def beep():
    try:
        import winsound
        winsound.Beep(880, 250)
    except Exception:
        print("\a", end="", flush=True)


def log_history(event: str, seconds: float = 0.0) -> None:
    new = not HISTORY_FILE.exists()
    with HISTORY_FILE.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        if new:
            w.writerow(["data_hora", "evento", "segundos"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), event, f"{seconds:.1f}"])


class Watcher:
    """Máquina de estados: dedo perto por X s → pausa; fora por Y s → volta."""

    def __init__(self, cfg: dict, tv: TV | None, loop: asyncio.AbstractEventLoop | None):
        self.cfg, self.tv, self.loop = cfg, tv, loop
        self.score = 0.0
        self.alerting = False
        self.paused_by_us = False
        self.clear_since = None
        self.alert_start = 0.0
        self.last_pause_cmd = 0.0
        self.count_today = 0

    def _tv(self, coro_name: str):
        if self.tv and self.loop:
            asyncio.run_coroutine_threadsafe(getattr(self.tv, coro_name)(), self.loop)

    def update(self, near: bool, dt: float, now: float) -> str:
        hold = self.cfg["tempo_para_pausar"]
        self.score = min(hold, self.score + dt) if near else max(0.0, self.score - dt * 0.5)

        if not self.alerting and self.score >= hold:
            self.alerting, self.alert_start, self.clear_since = True, now, None
            self.count_today += 1
            if self.tv is None:
                log.info("👉 Dedo na boca! (%dª vez hoje) — nenhuma TV vinculada.", self.count_today)
            elif not self.tv.connected.is_set():
                log.info("👉 Dedo na boca! (%dª vez hoje) — mas a TV não está conectada.", self.count_today)
            else:
                log.info("👉 Dedo na boca! (%dª vez hoje) Pausando a TV (estava: %s).",
                         self.count_today, self.tv.state_name)
            if self.tv:
                # Pausar o que já está pausado não faz mal. Só damos play depois
                # se não sabíamos que já estava pausado (pausado por um adulto).
                self.paused_by_us = not self.tv.paused
                self._tv("pause")
                self.last_pause_cmd = now
            if self.cfg["bip_no_computador"]:
                beep()
            log_history("dedo_na_boca")

        if self.alerting:
            # Se alguém der play com o dedo ainda na boca, pausa de novo.
            if near and self.tv and self.tv.playing and now - self.last_pause_cmd > 2:
                self._tv("pause")
                self.paused_by_us, self.last_pause_cmd = True, now
            if near:
                self.clear_since = None
            elif self.clear_since is None:
                self.clear_since = now
            elif now - self.clear_since >= self.cfg["tempo_para_voltar"]:
                secs = self.clear_since - self.alert_start
                log.info("✅ Dedo fora da boca (%.0f s).%s", secs,
                         " Voltando o vídeo." if self.paused_by_us and self.cfg["voltar_sozinho"] else "")
                if self.paused_by_us and self.cfg["voltar_sozinho"]:
                    self._tv("play")
                log_history("dedo_fora", secs)
                self.alerting, self.paused_by_us, self.score, self.clear_since = False, False, 0.0, None

        if self.alerting:
            return "DEDO NA BOCA"
        return "perto..." if near else "ok"


def run_detection(cfg: dict, tv: TV | None, loop, stop: threading.Event, show: bool) -> None:
    cam = Camera(cfg["camera_url"], cfg.get("rtsp_transport", "udp"))
    detector = Detector()
    watcher = Watcher(cfg, tv, loop)
    period = 1.0 / max(cfg["deteccoes_por_segundo"], 1)
    last_t, last_frame_t, last_status_print = None, 0.0, 0.0
    log.info("Vigiando… (Ctrl+C para sair)")
    try:
        while not stop.is_set():
            t_start = time.monotonic()
            frame, ft = cam.latest(skip_time=last_frame_t)
            if frame is None:
                time.sleep(0.02)
                continue
            last_frame_t = ft
            if time.time() - ft > 3:  # quadro velho: câmera travou
                time.sleep(0.1)
                continue
            # Imagens muito grandes só deixam tudo lento.
            if frame.shape[1] > 1280:
                frame = cv2.resize(frame, (1280, int(frame.shape[0] * 1280 / frame.shape[1])))

            th = cfg["sensibilidade"]
            det = detector.process(frame, th)
            now = time.monotonic()
            dt = 0.0 if last_t is None else min(now - last_t, 0.5)
            last_t = now
            status = watcher.update(det.near, dt, now)

            if now - last_status_print > 10:
                last_status_print = now
                if not det.person:
                    pessoa = "ninguém na imagem" if not det.mouth else "rosto tapado"
                else:
                    pessoa = "pessoa vista"
                dedo = (f"dedo mais perto da boca: {det.best:.2f} (pausa abaixo de {th:.2f})"
                        if det.best < 9 else "nenhuma mão perto do rosto")
                tv_txt = ("TV: não vinculada" if tv is None else
                          f"TV: conectada, {tv.state_name}" if tv.connected.is_set() else "TV: desconectada")
                log.info("Status — %s | %s | %s", pessoa, dedo, tv_txt)

            if show:
                tv_txt = "TV: conectada" if tv and tv.connected.is_set() else "TV: --"
                label = {"ok": "Tudo certo", "perto...": "Perto da boca...", "DEDO NA BOCA": "DEDO NA BOCA!"}[status]
                if not det.person:
                    label = "Ninguem na imagem" if not det.mouth else "Rosto tapado"
                cv2.imshow("Sopha Finger - calibrar (Q para sair)", draw(frame, det, th, f"{label}   {tv_txt}"))
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    stop.set()
                elif key in (ord("+"), ord("=")):
                    cfg["sensibilidade"] = round(min(cfg["sensibilidade"] + 0.02, 0.8), 2)
                    save_config(cfg)
                    log.info("Sensibilidade: %.2f", cfg["sensibilidade"])
                elif key == ord("-"):
                    cfg["sensibilidade"] = round(max(cfg["sensibilidade"] - 0.02, 0.08), 2)
                    save_config(cfg)
                    log.info("Sensibilidade: %.2f", cfg["sensibilidade"])

            elapsed = time.monotonic() - t_start
            if elapsed < period:
                time.sleep(period - elapsed)
    finally:
        cam.close()
        if show:
            cv2.destroyAllWindows()


async def main_async(cfg: dict, show: bool) -> None:
    loop = asyncio.get_running_loop()
    tv = TV(cfg["tv"]) if cfg.get("tv") else None
    if tv is None:
        log.warning("Nenhuma TV vinculada: vou só detectar (rode 'configurar' ou 'tv' para vincular).")
    stop = threading.Event()
    tv_task = asyncio.create_task(tv.run()) if tv else None
    det_thread = threading.Thread(target=run_detection, args=(cfg, tv, loop, stop, show), daemon=True)
    det_thread.start()
    try:
        while det_thread.is_alive():
            await asyncio.sleep(0.5)
            if tv and tv.auth != cfg.get("tv"):
                cfg["tv"] = tv.auth
                save_config(cfg)
    finally:
        stop.set()
        if tv_task:
            tv_task.cancel()


# --------------------------------------------------------------------------- configuração guiada

def local_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return None


def scan_rtsp(port: int = 554) -> list[str]:
    ip = local_ip()
    if not ip:
        return []
    net = ipaddress.ip_network(ip + "/24", strict=False)

    def probe(host):
        try:
            with socket.create_connection((str(host), port), timeout=0.6):
                return str(host)
        except OSError:
            return None

    with ThreadPoolExecutor(64) as ex:
        return [h for h in ex.map(probe, net.hosts()) if h and h != ip]


# Senhas que a Yoosee costuma vir de fábrica (ou que o app define sozinho em modelos antigos).
YOOSEE_DEFAULT_PASSWORDS = ["", "123", "888888", "admin", "12345678", "123456", "00000000"]


def _is_ip(text: str) -> bool:
    try:
        ipaddress.IPv4Address(text)
        return True
    except ValueError:
        return False


def ask(prompt: str, default: str = "") -> str:
    v = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return v or default


def setup_camera(cfg: dict) -> bool:
    print("\n=== Câmera ===")
    print("Procurando câmeras na rede (uns 10 segundos)…")
    found = scan_rtsp()
    if found:
        print("Aparelhos com vídeo (RTSP) encontrados:")
        for i, h in enumerate(found, 1):
            print(f"  {i}) {h}")
        hint = "1" if len(found) == 1 else "1, 2…"
        choice = ask(f"Digite o NÚMERO da lista ({hint}) ou o IP", "1")
        if choice.isdigit() and 0 < int(choice) <= len(found):
            ip = found[int(choice) - 1]
        elif _is_ip(choice):
            ip = choice
        else:
            # Ex.: o ID da Yoosee (7033825964), que não é endereço de rede.
            ip = found[0]
            print(f"'{choice}' não é um endereço de rede (o ID do app Yoosee não serve aqui).")
            print(f"Vou usar a câmera encontrada: {ip}")
    else:
        print("Não achei sozinho. Veja o IP no app Yoosee (câmera → Configurações → Rede)")
        print("ou na lista de aparelhos do seu roteador. É algo como 192.168.1.33,")
        print("não o ID da câmera no app.")
        ip = ask("IP da câmera (ex.: 192.168.0.25)")
        while ip and not _is_ip(ip):
            print("Isso não parece um IP (tem que ter 4 números separados por pontos).")
            ip = ask("IP da câmera (ex.: 192.168.0.25)")
    if not ip:
        return False

    print("\nA senha da câmera NÃO é a do seu e-mail do app: é uma senha do próprio aparelho.")
    print("Se você não sabe, só aperte Enter: vou testar as senhas de fábrica da Yoosee.")
    print("(Para definir uma: app Yoosee → câmera → Configurações → Configurações de segurança")
    print(" → Senha do administrador.)")
    user = ask("Usuário", "admin")
    pwd = input("Senha da câmera (Enter = não sei): ").strip()
    passwords = [pwd] if pwd else YOOSEE_DEFAULT_PASSWORDS
    paths = ["onvif1", "onvif2", "live/ch0", "11"] if pwd else ["onvif1", "onvif2"]
    for pw in passwords:
        for path in paths:
            auth = f"{urllib.parse.quote(user)}:{urllib.parse.quote(pw)}@" if pw else ""
            url = f"rtsp://{auth}{ip}:554/{path}"
            shown = f"senha {'(vazia)' if not pw else '****' if pwd else pw}"
            for transport in ("udp", "tcp"):
                print(f"Testando {ip} /{path} com {shown} via {transport.upper()} …")
                frame = grab_one_frame(url, timeout=8, transport=transport)
                if frame is None:
                    err = _AvCapture.last_error.lower()
                    if "401" in err or "unauthorized" in err:
                        print("   → a câmera recusou a senha.")
                    elif err:
                        print(f"   → não deu ({_AvCapture.last_error[:80]})")
                    continue
                snap = HERE / "foto_camera.jpg"
                cv2.imwrite(str(snap), frame)
                print(f"✅ Funcionou! Imagem {frame.shape[1]}x{frame.shape[0]}. Salvei uma foto em {snap}")
                if not pwd:
                    print("   Dica: essa é uma senha de fábrica. Vale trocar no app Yoosee depois")
                    print("   (e rodar a configuração de novo com a senha nova).")
                cfg["camera_url"] = url
                cfg["rtsp_transport"] = transport
                save_config(cfg)
                return True
    print("❌ Não consegui ver a imagem.")
    if pwd:
        print("   Confira a senha. Se não tiver certeza, rode de novo e aperte Enter na senha.")
    else:
        print("   Nenhuma senha de fábrica serviu. Defina uma senha no app Yoosee:")
        print("   câmera → Configurações → Configurações de segurança → Senha do administrador,")
        print("   e rode de novo digitando essa senha.")
    print("   Em alguns modelos também é preciso ativar 'ONVIF' nas configurações do app.")
    print("   Se o Windows perguntou sobre o Firewall e você negou, a imagem não chega:")
    print("   libere o Python em Painel de Controle → Firewall do Windows → Permitir um app.")
    return False


async def pair_tv_async(cfg: dict) -> bool:
    from pyytlounge import YtLoungeApi

    print("\n=== TV ===")
    print("Na TV, abra o app do YouTube e vá em:")
    print("  Configurações (engrenagem) → Vincular com código de TV  (ou 'Conectar com código')")
    print("Vai aparecer um código de 12 números.")
    code = ask("Digite o código que aparece na TV").replace(" ", "").replace("-", "")
    async with YtLoungeApi("Sopha Finger", logger=logging.getLogger("pyytlounge")) as api:
        try:
            ok = await api.pair(code)
        except Exception:
            ok = False
        if not ok:
            print("❌ Não deu certo. Confira o código (ele muda de tempos em tempos) e tente de novo.")
            return False
        cfg["tv"] = api.store_auth_state()
        save_config(cfg)
        print(f"✅ TV vinculada: {api.screen_name or 'YouTube na TV'}")
        if await api.connect():
            print("Teste: vou pausar e dar play no que estiver passando na TV…")
            await api.pause()
            await asyncio.sleep(3)
            await api.play()
        return True


async def test_tv_async(cfg: dict) -> None:
    if not cfg.get("tv"):
        print("Nenhuma TV vinculada. Rode 2-configurar.bat (ou: python sopha_tv.py tv).")
        return
    print("Deixe um vídeo TOCANDO no YouTube da TV.")
    tv = TV(cfg["tv"])
    task = asyncio.create_task(tv.run())
    try:
        await asyncio.wait_for(tv.connected.wait(), 20)
    except asyncio.TimeoutError:
        print("❌ Não consegui conectar na TV em 20 s. O app do YouTube está aberto na TV?")
        print("   Se estiver, vincule de novo: python sopha_tv.py tv  (ou 2-configurar.bat)")
        task.cancel()
        return
    await asyncio.sleep(2)
    print(f"✅ Conectado. Estado na TV: {tv.state_name}. Pausando…")
    print("   pausar:", "ok" if await tv.pause() else "FALHOU")
    await asyncio.sleep(4)
    print("   voltar a tocar:", "ok" if await tv.play() else "FALHOU")
    await asyncio.sleep(1)
    if cfg.get("tv") != tv.auth:
        cfg["tv"] = tv.auth
        save_config(cfg)
    print("Se a TV pausou e voltou, a parte da TV está funcionando.")
    task.cancel()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pyytlounge").setLevel(logging.CRITICAL)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "rodar"
    cfg = load_config()

    if cmd in ("configurar", "camera"):
        ok = setup_camera(cfg)
        while not ok and ask("Tentar de novo? (s/n)", "s").lower().startswith("s"):
            ok = setup_camera(cfg)
        if cmd == "camera":
            return
    if cmd in ("configurar", "tv"):
        ok = asyncio.run(pair_tv_async(cfg))
        while not ok and ask("Tentar de novo? (s/n)", "s").lower().startswith("s"):
            ok = asyncio.run(pair_tv_async(cfg))
        if cmd == "configurar":
            print("\nPronto! Agora rode 'calibrar' para ajustar, ou 'iniciar' para usar.")
        return

    if cmd == "testar-tv":
        asyncio.run(test_tv_async(cfg))
        return

    if not cfg["camera_url"]:
        print("Câmera não configurada. Rode primeiro: python sopha_tv.py configurar")
        sys.exit(1)
    try:
        asyncio.run(main_async(cfg, show=(cmd == "calibrar")))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
