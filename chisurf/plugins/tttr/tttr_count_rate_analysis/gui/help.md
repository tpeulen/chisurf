# Count Rate Analysis

Measure the mean count rate of every detector channel in many photon files, to compare measurements, find a drifting focus or check a background file.

## What goes in

Photon files (TTTR) or photon streams of a container, from the **Input** table. The detector setup says which routing channels and micro-time ranges form a channel. [Load example](chisurf:example/tttr_count_rate_analysis) queues a simulated measurement with two detectors and its setup.

## Steps

1. Choose or edit the [detector setup](chisurf:tool/tttr_count_rate_analysis#setup_source).
2. Pick the files in the **Input** table and press **Use selected**. **Remove** takes a file off the list.
3. Press [Calculate](chisurf:tool/tttr_count_rate_analysis#calculate).
4. Press [Save](chisurf:tool/tttr_count_rate_analysis#save) to write the table as text separated by tabs.

## Results

- **Count rate per file**: the rate of each channel in kHz, file by file. A trend over the files means that focus, concentration or laser power changed.
- **Results per channel**: for each channel the mean and the standard deviation of the rate over the files, the number of photons and the measurement time in seconds.

The rate is the number of photons divided by the measurement time. The scatter between equal measurements should be close to the square root of the photon number divided by the time; a much larger standard deviation is a change of the sample or the instrument.

## Problems

- A channel with zero counts: the routing channel or the micro-time range of the setup does not fit the file.
- The rate of a single-molecule file is an average over bursts and background. For the background alone use [Burst Background Estimation](chisurf:tool/burst_background).

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Intensity traces: counting photons in time bins](docs/concepts/intensity_traces.md)
- Guide: [The photon-data tools and count rates (Tools › Photon data)](docs/guides/101_photon_data_tools.md)
