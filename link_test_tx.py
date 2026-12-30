#!/usr/bin/env python3
"""Send numbered, CRC-protected packets: Pi -> SPI -> STM32 transmitter -> OFDM -> receiver.

Usage:  python3 ~/link_test_tx.py          (1000 packets)
        python3 ~/link_test_tx.py 5000     (5000 packets)
"""
import binascii
import os
import sys
import time

BUF_READY_PIN = 17          # BCM 17 (physical pin 11) <- STM32 PD13
SPI_SPEED_HZ = 4_000_000

DATA_SIZE = 500             # useful bytes per packet (video data later)
PACKET_SIZE = 508           # sync 2 + sequence 2 + length 2 + data 500 + CRC 2


def link_packet(seq, data):
    """The packet that travels over the power line and is checked by the receiver."""
    body = b"\xD3\x91" + (seq & 0xFFFF).to_bytes(2, "little")
    body += len(data).to_bytes(2, "little") + data.ljust(DATA_SIZE, b"\x00")
    return body + binascii.crc_hqx(body, 0xFFFF).to_bytes(2, "little")


def spi_packet(seq, payload):
    """The 512-byte SPI wrapper checked by the transmitter board."""
    x = seq & 0xFF
    for b in payload:
        x ^= b
    return bytes([0xAA, 0x55, seq & 0xFF, x]) + payload


def main():
    import spidev
    import RPi.GPIO as GPIO

    total = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(BUF_READY_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
    spi = spidev.SpiDev()
    spi.open(0, 0)
    spi.max_speed_hz = SPI_SPEED_HZ
    spi.mode = 0

    sent = 0
    waits = 0
    start = time.time()
    try:
        print(f"Sending {total} packets...")
        for seq in range(total):
            pkt = spi_packet(seq, link_packet(seq, os.urandom(DATA_SIZE)))
            wait_start = time.time()
            while GPIO.input(BUF_READY_PIN) == GPIO.LOW:
                waits += 1
                time.sleep(0.0001)
                if time.time() - wait_start > 2:
                    print("STOPPED: PD13 stayed LOW for 2 s. Check the PD13 wire, GND "
                          "and that the transmitter board is running.")
                    return
            spi.xfer2(list(pkt))
            sent += 1
    except KeyboardInterrupt:
        print("Stopped by user")
    finally:
        spi.close()
        GPIO.cleanup()
        t = time.time() - start
        print(f"Sent {sent} packets in {t:.2f} s ({sent * PACKET_SIZE * 8 / t / 1000:.1f} kbps)")
        print(f"PD13 wait loops: {waits}")


if __name__ == "__main__":
    main()
