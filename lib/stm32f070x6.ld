/* STM32F070x6: 32 KiB flash and 6 KiB SRAM. */
MEMORY {
    IROM (r x) : ORIGIN = 0x08000000, LENGTH = 32k
    IRAM (rw ) : ORIGIN = 0x20000000, LENGTH = 6k
}
