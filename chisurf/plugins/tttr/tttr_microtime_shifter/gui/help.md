# Microtime Shifter

Shift the micro times of each detector so that all of them start at the same channel. Cables and electronics delay the detectors differently; without a common start, one micro-time window cannot serve all of them.

## What goes in

Photon files (TTTR) from the **Input** table, all with the same number of micro-time channels. A stream of a container has to be unpacked first with [⇄ .pto](chisurf:tool/tttr_to_pto). [Load example](chisurf:example/microtime_shifter) brings a file with shifted detectors.

## Steps

1. Pick the files and press **Use selected**. The [histogram](chisurf:tool/microtime_shifter#histogram) shows the sum of the files for each routing channel.
2. Set the [Trigger level](chisurf:tool/microtime_shifter#trigger_level) (yellow line) to a count at which the rising edges are steep.
3. Set the [Target bin](chisurf:tool/microtime_shifter#trigger_position) (green line), the channel at which all edges shall lie.
4. Press [Auto align](chisurf:tool/microtime_shifter#auto_align). The [shifts](chisurf:tool/microtime_shifter#channel_shifts) appear in the table and can be changed by hand; **Global shift** moves all detectors.
5. Press [Save shifted…](chisurf:tool/microtime_shifter#save_dialog). With several files you choose a folder.

[Register shifts in MMFDB](chisurf:tool/microtime_shifter#register) stores the shifted files in the database together with their originals and the shifts.

## Results

A new file for each input, in which a photon in channel b lies in channel (b + global shift + shift of its detector) modulo the number of channels. Nothing is lost: photons that leave at one end come in at the other. The originals are not changed. After the shift the rising edges of all detectors lie on top of each other.

## Problems

- The edge is found at the first channel: the level is below the background. A level above the maximum of a detector finds the maximum instead of the edge.
- The edges coincide but not the peaks: the detectors have responses of different width. A shift cannot correct this; measure an IRF for each detector.
- Use the same shifts for sample, IRF and background.

## Learn more

- Introduction: [Introduction to fluorescence decays](docs/getting_started/intro_decays.md)
- Theory: [Micro-time shift: putting detectors on one time axis](docs/concepts/microtime_shift.md)
- Guide: [Aligning detectors in micro time (Micro-time Shifter)](docs/guides/88_microtime_shifter.md)
- Guide: [Handling TTTR files](docs/guides/12_handling_tttr_files.md)
