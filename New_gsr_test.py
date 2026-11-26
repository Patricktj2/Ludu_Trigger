from machine import Pin, ADC, PWM
from time import sleep, sleep_ms, ticks_ms, ticks_diff
import network
import urequests
import config

wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.connect(config.WIFI_SSID, config.WIFI_PASS)
while not wlan.isconnected():
    sleep_ms(200)
print("WiFi forbundet")

def send_maaling(vaerdi):
    start = ticks_ms()
    try:
        r = urequests.post(
            config.API_URL + "/maalinger",
            json={"session_id": config.SESSION_ID, "sensor": "gsr", "vaerdi": vaerdi},
            headers={"Authorization": "Bearer " + config.API_TOKEN},)
        print("Sendt", vaerdi, "- svar", r.status_code, "-", ticks_diff(ticks_ms(), start), "ms")
        r.close()
    except Exception as e:
        print("Fejl ved at sende:", e)

adc = ADC(Pin(32))
adc.atten(ADC.ATTN_11DB)
motor = PWM(Pin(25), freq=1000)
motor.duty_u16(0)
hvile = []      # De første 10 målinger
graense = None  # Udregnes når der er 10 målinger

while True:
    # 1. Mål
    gsr_value = 0
    for i in range(20):  # Gennemsnit af 20 målinger da signalet støjer
        gsr_value += adc.read()
        sleep_ms(5)
    gsr_value = gsr_value // 20

    if gsr_value < 2048:  # Over 2048 betyder ingen kontakt med fingrene
        modstand = (4096 + 2 * gsr_value) * 10000 / (2048 - gsr_value)
        us = round(1000000 / modstand, 2)  # Ledningsevne i µS
        print(us)

        # 2. Hvileniveau eller vibration
        if graense is None:
            hvile.append(us)
            if len(hvile) == 10:
                graense = sum(hvile) / 10 * 1.15  # 15 % over gennemsnittet
                print("Grænse:", graense)
        elif us > graense:
            print("Vibration")
            motor.duty_u16(int(65535 * 0.6))
            sleep(0.5)
            motor.duty_u16(0)

        # 3. Send målingen til sidst
        send_maaling(us)
    else:
        print("Ingen kontakt")