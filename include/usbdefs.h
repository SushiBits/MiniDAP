/**
 * @file usbdefs.h
 * 
 * Static metadata used for USB peripheral.
 */

#ifndef _USBDEFS_H_
#define _USBDEFS_H_

#include "stm32f0xx.h"
#include "usb_std.h"
#include "usb_hid.h"

#define USB_VID 0x0002 // Ingram, deprecated VID.
#define USB_PID 0xDA70 // References STM32F070F6, but used for multiple chips.

#define USB_STRING_VENDOR "SushiBits"
#define USB_STRING_PRODUCT "MiniDAP CMSIS-DAP"

#define USB_EPC_SIZE 8 // Control EP
#define USB_EPD_SIZE 64 // Data EP
#define USB_HID_IF 0
#define USB_HID_RX_EP (USB_EPDIR_IN | 0x01)
#define USB_HID_TX_EP (USB_EPDIR_OUT | 0x01)

#if defined(_USBMAIN_C_)

static const uint8_t hid_report_desc[] = {
    HID_USAGE_PAGE(0xFF),
    HID_USAGE(1),
    HID_COLLECTION(HID_APPLICATION_COLLECTION),
        HID_LOGICAL_MINIMUM(0),
        HID_LOGICAL_MAXIMUM(0xFF),
        HID_REPORT_SIZE(8),
        HID_REPORT_COUNT(64),
        HID_USAGE(1),
        HID_INPUT(HID_IOF_DATA | HID_IOF_VARIABLE | HID_IOF_ABSOLUTE),
        HID_REPORT_COUNT(64),
        HID_USAGE(1),
        HID_OUTPUT(HID_IOF_DATA | HID_IOF_VARIABLE | HID_IOF_ABSOLUTE),
    HID_END_COLLECTION
};

static const struct usb_device_descriptor device_desc = {
    .bLength            = sizeof(struct usb_device_descriptor),
    .bDescriptorType    = USB_DTYPE_DEVICE,
    .bcdUSB             = VERSION_BCD(1,1,0),
    .bDeviceClass       = USB_CLASS_HID,
    .bDeviceSubClass    = USB_HID_SUBCLASS_NONBOOT,
    .bDeviceProtocol    = USB_HID_PROTO_NONBOOT,
    .bMaxPacketSize0    = USB_EPC_SIZE,
    .idVendor           = USB_VID,
    .idProduct          = USB_PID,
    .bcdDevice          = VERSION_BCD(1,0,0),
    .iManufacturer      = 1,
    .iProduct           = 2,
    .iSerialNumber      = INTSERIALNO_DESCRIPTOR,
    .bNumConfigurations = 1,
};

static const struct usb_config {
    struct usb_config_descriptor        config;
    struct usb_interface_descriptor     hid;
    struct usb_hid_descriptor           hid_desc;
    struct usb_endpoint_descriptor      hid_ep[2];
} config_desc = {
    .config = {
        .bLength                = sizeof(struct usb_config_descriptor),
        .bDescriptorType        = USB_DTYPE_CONFIGURATION,
        .wTotalLength           = sizeof(struct usb_config),
        .bNumInterfaces         = 1,
        .bConfigurationValue    = 1,
        .iConfiguration         = NO_DESCRIPTOR,
        .bmAttributes           = USB_CFG_ATTR_RESERVED | USB_CFG_ATTR_SELFPOWERED,
        .bMaxPower              = USB_CFG_POWER_MA(500),
    },
    .hid = {
        .bLength                = sizeof(struct usb_interface_descriptor),
        .bDescriptorType        = USB_DTYPE_INTERFACE,
        .bInterfaceNumber       = USB_HID_IF,
        .bAlternateSetting      = 0,
        .bNumEndpoints          = 2,
        .bInterfaceClass        = USB_CLASS_HID,
        .bInterfaceSubClass     = USB_HID_SUBCLASS_NONBOOT,
        .bInterfaceProtocol     = USB_HID_PROTO_NONBOOT,
        .iInterface             = NO_DESCRIPTOR,
    },
    .hid_desc = {
        .bLength                = sizeof(struct usb_hid_descriptor),
        .bDescriptorType        = USB_DTYPE_HID,
        .bcdHID                 = VERSION_BCD(1,0,0),
        .bCountryCode           = USB_HID_COUNTRY_NONE,
        .bNumDescriptors        = 1,
        .bDescriptorType0       = USB_DTYPE_HID_REPORT,
        .wDescriptorLength0     = sizeof(hid_report_desc),
    },
    .hid_ep = {
        {
            .bLength                = sizeof(struct usb_endpoint_descriptor),
            .bDescriptorType        = USB_DTYPE_ENDPOINT,
            .bEndpointAddress       = USB_HID_RX_EP,
            .bmAttributes           = USB_EPTYPE_INTERRUPT,
            .wMaxPacketSize         = USB_EPD_SIZE,
            .bInterval              = 1,
        },
        {
            .bLength                = sizeof(struct usb_endpoint_descriptor),
            .bDescriptorType        = USB_DTYPE_ENDPOINT,
            .bEndpointAddress       = USB_HID_TX_EP,
            .bmAttributes           = USB_EPTYPE_INTERRUPT,
            .wMaxPacketSize         = USB_EPD_SIZE,
            .bInterval              = 1,
        },
    },
};

static const struct usb_string_descriptor lang_desc     = USB_ARRAY_DESC(USB_LANGID_ENG_US);
static const struct usb_string_descriptor manuf_desc_en = USB_STRING_DESC(USB_STRING_VENDOR);
static const struct usb_string_descriptor prod_desc_en  = USB_STRING_DESC(USB_STRING_PRODUCT);
static const struct usb_string_descriptor *const usb_string_table[] = {
    &lang_desc,
    &manuf_desc_en,
    &prod_desc_en,
};

#endif // defined(_USBMAIN_C_)

#endif // defined(_USBDEFS_H_)
