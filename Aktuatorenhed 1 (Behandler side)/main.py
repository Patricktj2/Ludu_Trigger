from machine import Pin, PWM
from time import sleep
import network
import urequests
import config

SERVO_PIN = 18
servo = PWM(Pin(SERVO_PIN), freq=50)        

def set_servo_vinkel(vinkel):
    vinkel = max(0, min(180, vinkel))       
    min_us = 500                            
    max_us = 2400                           
    puls_us = min_us + (vinkel / 180) * (max_us - min_us)
    duty = int((puls_us / 20000) * 65535)   
    servo.duty_u16(duty)

wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.config(txpower=8)
wlan.config(pm=wlan.PM_NONE)                
wlan.connect(config.WIFI_SSID, config.WIFI_PASS)
while not wlan.isconnected():
    sleep(0.2)
print("WiFi forbundet")

headers = {"Authorization": "Bearer " + config.API_TOKEN}

def paa_gambling():
    try:
        r = urequests.get(config.API_URL + "/maaling/status", headers=headers)
        maal = r.json()["maal"]
        r.close()
        return maal
    except Exception as e:
        print("Fejl ved status:", e)
        return False                        

set_servo_vinkel(0)                         
sidste = False

while True:
    gambling = paa_gambling()
    if gambling != sidste:                  
        if gambling:
            print("Klienten er på et gambling-domæne")
            set_servo_vinkel(90)
        else:
            print("Klienten er ikke på et gambling-domæne")
            set_servo_vinkel(0)
        sidste = gambling
    sleep(5)                               