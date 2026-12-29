# Audifier

Listen to a photon stream and see it as a picture of time against micro time or lifetime. This is for teaching and for finding unusual events; it is not an analysis.

## What goes in

A photon stream (TTTR) from the **Photon stream** tab. [Load example](chisurf:example/tttr_audifier) brings one. A Becker & Hickl `.spc` file needs its type in the detector setup first.

## Steps

1. Click the stream in the table of the **Photon stream** tab.
2. Check the [detectors](chisurf:tool/tttr_audifier#detector_rows) and their colours, and the [notes](chisurf:tool/tttr_audifier#channel_rows) of the channels: chord, pitch, gain and micro-time range.
3. Choose **Mode**: *Micro-time* or *Lifetime*. Enter the range of the lifetimes in ns.
4. Press [Update](chisurf:tool/tttr_audifier#update).
5. Press [Play / Resume](chisurf:tool/tttr_audifier#play). A white line follows the sound.
6. [Save WAV](chisurf:tool/tttr_audifier#save_wav) writes the sound to a file.

**Range start** and **Range end** are seconds from the start of the measurement; an end of 0 means the whole rest.

## Results

The picture has the time from left to right and the micro time or lifetime from bottom to top. The colour stands for the detector, the brightness for the number of photons. The loudness follows the count rate.

## Problems

- The lifetimes of the picture come from a smoothed inversion without the instrument response. Fit the decay to get a value.
- There is no sound: this computer has no audio output. **Save WAV** still works.

## Learn more

- Theory: [The two clocks of a photon record](docs/concepts/tttr_stream_tools.md)
- Guide: [Audifier: photon streams as sound and as a waterfall](docs/guides/94_tttr_audifier.md)
- Guide: [Detector setup: channels, PIE windows, timing and LUTs](docs/guides/87_channel_definition.md)
