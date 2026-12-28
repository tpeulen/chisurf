# Updates & Packages

Check whether there is a newer ChiSurf, read what changed, and install it.

## Steps

1. Press [Check for Updates](chisurf:tool/updater#check_for_updates). The window does this once by itself when it opens.
2. Pick a [version](chisurf:tool/updater#selected_version) and read [what changed](chisurf:tool/updater#changelog) since the version before it.
3. Save your project.
4. Press [Update Now](chisurf:tool/updater#ask_update). It asks first, then **closes all windows of ChiSurf** and continues in a window of its own. Start ChiSurf again when it has finished.

[Startup behavior](chisurf:tool/updater#check_on_startup): **Check for updates on startup** looks for a version at each start, **Ignore updates** stops the question about it. Both are saved at once.

## Results

The installed version is shown at the top. The status line says whether a newer one was found. [Package Manager](chisurf:tool/updater#open_package_manager) shows the packages of this installation.

## Problems

- No version is listed: there is no connection to the update server. ChiSurf works without it.
- The update stops with an error: read the text in the update window. The old version stays usable if no package was changed yet.
- Results differ after an update: the list of changes names corrected computations. Write the version with every result.

## Learn more

- Theory: [The application shell: settings, interface, account and help](docs/concepts/application_shell.md)
- Guide: [Updating ChiSurf (Updater)](docs/guides/90_updater.md)
