import time
import pyamdgpuinfo
import psutil


gpu = pyamdgpuinfo.get_gpu(0)

def start():
    gpu.start_utilisation_polling()
    psutil.cpu_percent()      # prime; the first call returns a meaningless 0.0
    time.sleep(1.1)           # let the first samples accumulate

def stop():
    gpu.stop_utilisation_polling()

def sample() -> dict:
    util = gpu.query_utilisation()
    mem = psutil.virtual_memory()
    return {
        "gpu_load": util["graphics_pipe"] * 100,
        "gpu_mhz": gpu.query_sclk() / 1e6,
        "vram_mb": gpu.query_vram_usage() / 2**20,
        "gtt_mb": gpu.query_gtt_usage() / 2**20,
        "gpu_temp": gpu.query_temperature(),
        "cpu_percent": psutil.cpu_percent(),
        "cpu_mhz": psutil.cpu_freq().current,
        "cpu_temp": cpu_temp(),
        "ram_available_mb": mem.available / 2**20,
        "ram_used_mb": mem.used / 2**20,
    }

def cpu_temp():
    for r in psutil.sensors_temperatures().get("k10temp", []):
        if r.label in ("Tctl", "Tdie"):
            return r.current
    return None

def format_stats(d: dict) -> dict[str, str]:
    if d is None:
        return {}
    return {
        "GPU Load": fmt(d["gpu_load"], ".1f", " %"),
        "GPU Clock": fmt(d["gpu_mhz"], ".0f", " MHz"),
        "VRAM Usage": fmt(d["vram_mb"], ".0f", " MB"),
        "GTT Usage": fmt(d["gtt_mb"], ".0f", " MB"),
        "GPU Temp": fmt(d["gpu_temp"], ".0f", " °C"),
        "CPU Usage": fmt(d["cpu_percent"], ".0f", " %"),
        "CPU Clock": fmt(d["cpu_mhz"], ".0f", " MHz"),
        "CPU Temp": fmt(d["cpu_temp"], ".0f", " °C"),
        "RAM Avail": fmt(d["ram_available_mb"], ".0f", " MB"),
        "RAM Used": fmt(d["ram_used_mb"], ".0f", " MB"),
    }

def fmt(v, spec=".0f", unit=""):
    return "n/a" if v is None else f"{v:{spec}}{unit}"

if __name__ == "__main__":
    start()
    try:
        while True:
            print(sample())
            time.sleep(1)
    except KeyboardInterrupt:
        pass