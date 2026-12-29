# Settings

All settings of ChiSurf in one window: a list of pages on the left, the chosen page on the right.

## Steps

1. Type into the [search box](chisurf:tool/setup#search) to shorten the list. Enter opens the first page that is left.
2. Click a [page](chisurf:tool/setup#destinations). [Next and Back](chisurf:tool/setup#next) walk through the list; the double arrow visits all remaining pages one after the other.

| Page | What it sets |
|---|---|
| Getting Started | the first settings after the installation, step by step |
| ChiSurf Settings, Theme, Fonts, [Styles](chisurf:settings/style), [Plots](chisurf:settings/plots) | how the program and its plots look and behave |
| Acquisition | recording photons |
| [Channel Definition](chisurf:tool/setup_channel_definition), [FCS Definitions](chisurf:tool/fcs_channel_preset), [TTTR LUT Tools](chisurf:tool/tttr_lut_tools) | the detectors of your microscope, the pairs that are correlated, the correction of the time axis |
| Models, Plugins, Plugin Check | which fit models and tools are offered |
| User Editor, AI Settings | accounts; the assistant |
| [FRET distance axis](chisurf:settings/fret_rda) | range and steps of the distance axis of the FRET models |
| Zenodo | the account for deposits |
| Updates, Packages | new versions |

## When a change takes effect

- **Theme**, **Fonts** and **Acquisition** store every change at once.
- **ChiSurf Settings** and **Plots** wait for **Save** or **Apply**.
- **Updates** and **Packages** do something only when you press a button.

A page keeps what you typed while you look at another one. **Step help** and **Step guide** beside the name of a page explain that page.

## Problems

- A page says why it cannot be shown and offers **Retry**. The other pages are not affected.

## Learn more

- Theory: [The application shell: settings, interface, account and help](docs/concepts/application_shell.md)
- Guide: [The Settings window: one list, every settings panel](docs/guides/97_settings_hub.md)
