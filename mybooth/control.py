import logging
import threading
import pygame

try:
    import RPi.GPIO as GPIO
except Exception as exc:
    GPIO = None
    _GPIO_IMPORT_ERROR = exc


class ButtonHandler(threading.Thread):
    def __init__(self, pin, func, edge='both', bouncetime=200):
        super().__init__(daemon=True)

        self.edge = edge
        self.func = func
        self.pin = pin
        self.bouncetime = float(bouncetime)/1000

        self.lastpinval = GPIO.input(self.pin)
        self.lock = threading.Lock()

    def __call__(self, *args):
        if not self.lock.acquire(blocking=False):
            return

        t = threading.Timer(self.bouncetime, self.read, args=args)
        t.start()
        

    def read(self, *args):
        pinval = GPIO.input(self.pin)

        if (
                ((pinval == 0 and self.lastpinval == 1) and
                 (self.edge in ['falling', 'both'])) or
                ((pinval == 1 and self.lastpinval == 0) and
                 (self.edge in ['rising', 'both']))
        ):
            self.func(*args)

        self.lastpinval = pinval
        self.lock.release()


def add_button_event(button):
    ev=pygame.event.Event(pygame.USEREVENT,{"button":button})
    # only if user input is allowed
    if not pygame.event.get_blocked(pygame.USEREVENT):
        pygame.event.post(ev)
    else:
        pass
        #print("INPUT: input from buttons blocked")
    #print(f"INPUT: pushed {button}")


def init_gpio():
    if GPIO is None:
        logging.getLogger('mybooth').warning(
            f'GPIO: nicht verfügbar ({_GPIO_IMPORT_ERROR}); Tastatur und Maus werden verwendet.')
        return False
    try:
        GPIO.setmode(GPIO.BOARD)
        GPIO.setup(16, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        GPIO.setup(18, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        GPIO.setup(22, GPIO.IN, pull_up_down=GPIO.PUD_UP)

        btn_1_hndlr = ButtonHandler(16, add_button_event, edge='falling', bouncetime=50)
        btn_2_hndlr = ButtonHandler(18, add_button_event, edge='falling', bouncetime=50)
        btn_3_hndlr = ButtonHandler(22, add_button_event, edge='falling', bouncetime=50)
        btn_1_hndlr.start()
        btn_2_hndlr.start()
        btn_3_hndlr.start()
        GPIO.add_event_detect(16, GPIO.RISING, callback=btn_1_hndlr)
        GPIO.add_event_detect(18, GPIO.RISING, callback=btn_2_hndlr)
        GPIO.add_event_detect(22, GPIO.RISING, callback=btn_3_hndlr)
        return True
    except Exception as exc:
        logging.getLogger('mybooth').warning(
            f'GPIO: Initialisierung fehlgeschlagen ({exc}); Tastatur und Maus werden verwendet.')
        return False

