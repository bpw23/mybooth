import logging
import threading
import time
import pygame

try:
    import RPi.GPIO as GPIO
except Exception as exc:
    GPIO = None
    _GPIO_IMPORT_ERROR = exc


BUTTON_PINS = (16, 18, 22)
POLL_INTERVAL = 0.02
BOUNCE_TIME = 0.05
_gpio_stop_event = None
_gpio_thread = None


def _stop_polling():
    global _gpio_stop_event, _gpio_thread
    if _gpio_stop_event is not None:
        _gpio_stop_event.set()
    if _gpio_thread is not None:
        _gpio_thread.join(timeout=0.2)
    _gpio_stop_event = None
    _gpio_thread = None


def _start_polling():
    global _gpio_stop_event, _gpio_thread
    _gpio_stop_event = threading.Event()
    _gpio_thread = threading.Thread(
        target=_poll_buttons,
        args=(_gpio_stop_event,),
        name='gpio-buttons',
        daemon=True,
    )
    _gpio_thread.start()


def _poll_buttons(stop_event):
    try:
        last_values = {pin: GPIO.input(pin) for pin in BUTTON_PINS}
        last_events = {pin: 0.0 for pin in BUTTON_PINS}
        while not stop_event.is_set():
            now = time.monotonic()
            for pin in BUTTON_PINS:
                value = GPIO.input(pin)
                if (
                    last_values[pin] == 1
                    and value == 0
                    and now - last_events[pin] >= BOUNCE_TIME
                ):
                    add_button_event(pin)
                    last_events[pin] = now
                last_values[pin] = value
            stop_event.wait(POLL_INTERVAL)
    except Exception as exc:
        logging.getLogger('mybooth').warning(
            f'GPIO: Tasten-Polling fehlgeschlagen ({exc})')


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

    _stop_polling()
    try:
        GPIO.cleanup()
        GPIO.setmode(GPIO.BOARD)
        for pin in BUTTON_PINS:
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

        try:
            for pin in BUTTON_PINS:
                GPIO.add_event_detect(
                    pin, GPIO.FALLING, callback=add_button_event,
                    bouncetime=50)
        except Exception as edge_exc:
            for pin in BUTTON_PINS:
                try:
                    GPIO.remove_event_detect(pin)
                except Exception:
                    pass
            logging.getLogger('mybooth').warning(
                f'GPIO: Edge-Erkennung nicht verfügbar ({edge_exc}); nutze Polling.')
            _start_polling()
        logging.getLogger('mybooth').info(
            'GPIO: Tasten initialisiert (BOARD 16, 18, 22).')
        return True
    except Exception as exc:
        logging.getLogger('mybooth').warning(
            f'GPIO: Initialisierung fehlgeschlagen ({exc}); Tastatur und Maus werden verwendet.')
        return False


def close_gpio():
    _stop_polling()
    if GPIO is not None:
        try:
            GPIO.cleanup()
        except Exception as exc:
            logging.getLogger('mybooth').warning(
                f'GPIO: Cleanup fehlgeschlagen ({exc})')

