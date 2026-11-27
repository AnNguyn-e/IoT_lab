import subprocess
import time
from gpiozero import OutputDevice

PINS = {"LED": 23, "BUZZER": 24, "IN1": 27, "IN2": 22, "ENA": 18, "SERVO": 25}


def show(tag):
  out = subprocess.run(
      ["pinctrl", "get", ",".join(str(p) for p in PINS.values())],
      capture_output=True,
      text=True,
  ).stdout
  print(f"--- {tag} ---\n{out}", flush=True)


devs = {n: OutputDevice(p) for n, p in PINS.items()}
show("tat het")
for n in ("LED", "BUZZER", "IN1", "ENA"):
  devs[n].on()
show("LED, BUZZER, IN1, ENA = ON")
time.sleep(2)
for d in devs.values():
  d.off()
  d.close()
