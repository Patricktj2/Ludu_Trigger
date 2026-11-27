
from machine import Pin, PWM
from time import sleep

#Sweep-test af MG90S servo (aktuatorenhed 2)
#ESP32 
#GPIO 18

SERVO_PIN = 18

# Start servo med lav hastighed, for ikke at risk at fry noget (50 Hz)
servo = PWM(Pin(SERVO_PIN), freq=50)


def set_servo_vinkel(vinkel):
    # Begrænser vinklen den skal rotatere i til 0-180 grader (Så den ikke kører over 180) (Bare for test så jeg kan se det virker)
    vinkel = max(0, min(180, vinkel))

    # Konverter vinkel til duty cycle
    min_us = 500
    max_us = 2400

    puls_us = min_us + (vinkel / 180) * (max_us - min_us)

    # 50 Hz = 20.000 mikrosekunder pr. periode
    duty = int((puls_us / 20000) * 65535)

    servo.duty_u16(duty)


# Start i midterposition
set_servo_vinkel(90)
sleep(1)

print("Servo-test starter")

while True:

    print("0 -> 180")

    for vinkel in range(0, 181, 5):
        set_servo_vinkel(vinkel)
        sleep(0.03)

    sleep(0.5)

    print("180 -> 0")

    for vinkel in range(180, -1, -5):
        set_servo_vinkel(vinkel)
        sleep(0.03)

    sleep(0.5)
