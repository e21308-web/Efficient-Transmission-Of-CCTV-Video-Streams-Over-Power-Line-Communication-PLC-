import time
import spidev
import RPi.GPIO as GPIO

BUF_READY_PIN = 17      # BCM GPIO 17 (Physical Pin 11) -> STM32 PD13
PKT_SIZE = 512
PAYLOAD_SIZE = 508
SPI_SPEED_HZ = 4_000_000  # 4 MHz (clean and reliable over jumper wires)

GPIO.setmode(GPIO.BCM)
GPIO.setup(BUF_READY_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

spi = spidev.SpiDev()
spi.open(0, 0)            # /dev/spidev0.0 (CE0 = Physical Pin 24 -> STM32 PB12)
spi.max_speed_hz = SPI_SPEED_HZ
spi.mode = 0              # CPOL=0, CPHA=0 (matches STM32 Motorola 1 Edge)

def build_packet(seq: int, payload: bytes) -> list[int]:
    padded = payload.ljust(PAYLOAD_SIZE, b"\x00")[:PAYLOAD_SIZE]
    xor_val = seq & 0xFF
    for b in padded:
        xor_val ^= b
    pkt = bytearray([0xAA, 0x55, seq & 0xFF, xor_val]) + padded
    return list(pkt)

try:
    print("Streaming 1,000 test packets (508 KB) over SPI to STM32...")
    seq = 0
    total_packets = 1000
    t_start = time.time()

    # Deterministic ramp pattern to verify bit-exact delivery
    test_payload = bytes((i & 0xFF) for i in range(PAYLOAD_SIZE))

    for _ in range(total_packets):
        # Wait until STM32 PD13 is HIGH (ring buffer ready)
        while GPIO.input(BUF_READY_PIN) == GPIO.LOW:
            time.sleep(0.0001)

        pkt = build_packet(seq, test_payload)
        spi.xfer2(pkt)
        seq = (seq + 1) & 0xFF

    elapsed = time.time() - t_start
    kbps = (total_packets * PAYLOAD_SIZE * 8) / (elapsed * 1000)
    print(f"Done! Sent {total_packets} packets in {elapsed:.2f}s ({kbps:.1f} kbps sustained)")

finally:
    spi.close()
    GPIO.cleanup()
