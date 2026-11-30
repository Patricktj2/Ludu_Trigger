from machine import Pin, ADC, PWM
from time import sleep, sleep_ms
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
                json={"session_id": config.SESSION_ID, "sensor": "gsr", "vaerdi": vaerdi})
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

while True:
    if not maaler:              
        sleep_ms(100)
        continue

    total = 0
    for i in range(20):         
        total += adc.read()
        sleep_ms(10)
    gsr_value = total // 20

    if 0 < gsr_value < 2048:    
        R = (4096 + 2 * gsr_value) * 10000 / (2048 - gsr_value)   
        us = round(1000000 / R, 2)                               
        print(us)
        send_maaling(us)

        if not hvile_faerdig:
            hvile.append(us)
            if len(hvile) == 10:
                graense = sum(hvile) / 10 * 1.15    
                print("Grænse:", graense)
                maaler = False
                hvile_faerdig = True
        elif us > graense:      
            motor.duty_u16(39321)   
            sleep_ms(500)
            motor.duty_u16(0)

    sleep_ms(500)