from machine import Pin, ADC, PWM
from time import sleep, sleep_ms, ticks_ms, ticks_diff
import network
import urequests
import config

wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.config(txpower=8)
wlan.connect(config.WIFI_SSID, config.WIFI_PASS)
while not wlan.isconnected():
    sleep_ms(200)
print("WiFi forbundet")

def send_maaling(vaerdi):
    try:
        r = urequests.post(
            config.API_URL + "/maalinger",
            json={"session_id": config.SESSION_ID, "sensor": "puls", "vaerdi": vaerdi},
            headers={"Authorization": "Bearer " + config.API_TOKEN},)
        print("Sendt", vaerdi, "- svar", r.status_code)
        r.close()
    except Exception as e:
        print("Fejl ved at sende:", e)

adc = ADC(Pin(32))
adc.atten(ADC.ATTN_11DB)
motor = PWM(Pin(25), freq=1000)
motor.duty_u16(0)
beat = False
last_beat = ticks_ms() # Skal være der for at lave en start last_beat værdi
hvile = []      # De første 10 målinger
graense = None  # Udregnes når der er 10 målinger

while True:
    puls_value = adc.read()
    sleep_ms(10)

    if puls_value > 2500 and not beat:
        beat = True
        current_beat = ticks_ms()
        difference = ticks_diff(current_beat, last_beat)
        bpm = 60000 // difference # Bruger // i stedet for / for at fjerne decimaler
        last_beat = current_beat

        if difference > 300 and difference < 2000: # Skipper urealistiske værdier (over 200 og under 30 bpm)
            print(bpm)
            send_maaling(bpm)

            if graense is None:
                hvile.append(bpm)
                if len(hvile) == 10:
                    graense = sum(hvile) / 10 * 1.10  # 10 % over gennemsnittet af de 10 målinger
                    print("Grænse:", graense)
            elif bpm > graense:
                print("Vibration")
                motor.duty_u16(int(65535 * 0.6))  # Vibrer med 60 % styrke
                sleep(0.5)
                motor.duty_u16(0)
                last_beat = ticks_ms() - 3000  # Næste slag bruges kun som nyt startpunkt

    elif puls_value < 1500:
        beat = False
