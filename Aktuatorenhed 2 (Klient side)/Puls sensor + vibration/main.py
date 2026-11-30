from machine import Pin, ADC, PWM
from time import sleep, sleep_ms, ticks_ms, ticks_diff
import network
import urequests
import _thread
import config

wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.config(txpower=8)          
wlan.config(pm=wlan.PM_NONE)    
wlan.connect(config.WIFI_SSID, config.WIFI_PASS)
while not wlan.isconnected():
    sleep_ms(200)
print("WiFi forbundet")

laas = _thread.allocate_lock()  
headers = {"Authorization": "Bearer " + config.API_TOKEN}

def send_maaling(vaerdi):
    with laas:
        try:
            r = urequests.post(config.API_URL + "/maalinger", headers=headers,
                json={"session_id": config.SESSION_ID, "sensor": "puls", "vaerdi": vaerdi})
            r.close()
        except Exception as e:
            print("Fejl ved at sende:", e)

def paa_gambling():
    with laas:
        try:
            r = urequests.get(config.API_URL + "/maaling/status", headers=headers)
            maal = r.json()["maal"]
            r.close()
            return maal
        except Exception as e:
            print("Fejl ved status:", e)
            return False

motor = PWM(Pin(25), freq=1000, duty_u16=0)
adc = ADC(Pin(32))
adc.atten(ADC.ATTN_11DB)

hvile = []                      
graense = 0
hvile_faerdig = False
maaler = True                   

def tjek_status():              
    global maaler
    while True:
        sleep(60)
        if hvile_faerdig:
            maaler = paa_gambling()

_thread.start_new_thread(tjek_status, ())

beat = False
last_beat = ticks_ms()          

while True:
    if not maaler:             
        sleep_ms(100)
        continue

    puls_value = adc.read()
    sleep_ms(10)

    if puls_value > 2500 and not beat:
        beat = True
        current_beat = ticks_ms()
        difference = ticks_diff(current_beat, last_beat)
        bpm = 60000 // difference   
        last_beat = current_beat

        if 300 < difference < 2000: 
            print(bpm)
            send_maaling(bpm)

            if not hvile_faerdig:
                hvile.append(bpm)
                if len(hvile) == 10:
                    graense = sum(hvile) / 10 * 1.10    
                    print("Grænse:", graense)
                    maaler = False
                    hvile_faerdig = True
            elif bpm > graense:     
                motor.duty_u16(39321)   
                sleep_ms(500)
                motor.duty_u16(0)
                last_beat = ticks_ms() - 3000   

    elif puls_value < 1500:
        beat = False