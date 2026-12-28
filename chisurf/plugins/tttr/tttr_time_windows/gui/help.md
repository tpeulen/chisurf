# TTTR→Time-Window BIDs

Cut a photon stream into equal pieces of time and store them like bursts, so that every burst tool can analyse the measurement piece by piece. This is useful for immobilized molecules, for solutions, and for changes over time.

## What goes in

Photon files or streams of a container from the [Input table](chisurf:tool/tttr_time_windows#workspace_input_rows). [Load example](chisurf:example/tttr_time_windows) brings one.

## Steps

1. Pick the streams and press **Use selected**. Click one in the list to see its count rate over time.
2. Set the [duration](chisurf:tool/tttr_time_windows#time_window) of a window in ms.
3. Check the [preview](chisurf:tool/tttr_time_windows#preview). Dashed lines mark the borders; more than 300 of them are not drawn.
4. Press [Process](chisurf:tool/tttr_time_windows#process).

An **output folder** is needed only for a file that has no container yet; without one the container is made beside the file.

## Results

The container of the measurement gets a run with the name of the duration, for example `time_window 10 ms`, that lists the first and the last photon of each window. It appears in the Datasets under its stream. The log gives the number of windows for each file.

## Problems

- Choose the duration by the number of photons: at 10 kHz, a window of 10 ms holds 100 photons. Below about 50, FRET efficiencies and lifetimes are dominated by noise.
- These are not bursts: most windows of a diluted sample hold background only.

## Learn more

- Theory: [File tools: operations on the container, not the measurement](docs/concepts/file_tools.md)
- Guide: [Handling TTTR files](docs/guides/12_handling_tttr_files.md)
