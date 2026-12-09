# Linux setup (Linux Mint 22 / Ubuntu 24.04)

## Mixxx 2.5
The distro package is 2.4; use the Mixxx PPA:

    sudo add-apt-repository -y ppa:mixxx/mixxx && sudo apt update && sudo apt install -y mixxx

## Numark NS7: the Ozzy driver
The NS7 (USB 15e4:0071) is not class compliant: Linux sees neither its audio nor its MIDI
without a driver. [Ozzy](https://github.com/mischa85/Ozzy) (MIT) is a reverse-engineered
ALSA driver for Ploytec-based devices, NS7 included (marked experimental; works here).
4 in / 4 out, **44.1 kHz only**. Install it with DKMS so it survives kernel updates:

    sudo apt install -y dkms build-essential linux-headers-$(uname -r)
    git clone https://github.com/mischa85/Ozzy.git
    sudo cp -r Ozzy /usr/src/ozzy-1.0.0 && sudo dkms install ozzy/1.0.0
    echo snd-usb-ozzy | sudo tee /etc/modules-load.d/ozzy.conf && sudo modprobe snd-usb-ozzy

The NS7 then shows up as **"Numark USB Audio Device"** (sound and MIDI).

## Mixxx sound settings for the NS7
Preferences → Sound Hardware: API **ALSA**, sample rate **44100 Hz**, buffer ~23 ms to start.
Main → Numark USB Audio Device channels 1-2, Headphones → channels 3-4.
(For a quick headphones-only test, put Main on 3-4.)

## Numark NSFX
Class compliant (USB 15e4:0076, MIDI only, no audio). Works without a driver.

## Recording what a controller sends (for mapping work)
`aseqdump` listens alongside Mixxx without disturbing it:

    aconnect -l                       # find the controller's client:port, e.g. 24:0
    aseqdump -p 24:0 | perl -MTime::HiRes=time -ne '$|=1; printf "%.5f %s", time, $_' > capture.txt
