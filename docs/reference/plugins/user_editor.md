---
type: Plugin Reference
title: User Editor
description: 'Manage the users registered in the MMFDB: create, edit and remove accounts.'
resource: chisurf/plugins/core/user_editor/
tags: [reference, plugins, user-editor, setup]
anchor: plugin-user_editor
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-user_editor)=
# User Editor

**In ChiSurf:** [Open the tool](chisurf:tool/user_editor) · [load the example](chisurf:example/user_editor) · [guided tour](chisurf:guide/user_editor)

Manage the accounts of the database (MMFDB): who they are, what they may do, and which one ChiSurf uses. You must be signed in as an administrator; otherwise the table stays empty.

## Steps

1. Select an account in the [table](chisurf:tool/user_editor#user_records), or press **New**.
2. Edit the fields on the right. [Administrator](chisurf:tool/user_editor#is_admin) allows a person to manage accounts.
3. For a new password press [Password...](chisurf:tool/user_editor#ask_password).
4. Press [Save](chisurf:tool/user_editor#do_save). **Revert** drops what is not saved.

## The table

One row per account.

| Column | Meaning |
|---|---|
| **User** | Display name, falling back to the username. |
| **Username** | How the account is addressed. Renaming changes it. |
| **Role** | Free text with a list of common choices. |
| **Admin** | May list, edit and delete users. |
| **Autologin** | May sign in without a password. |
| **★ Active** | The account ChiSurf uses for its own MMFDB connections. |

Type in the filter box above the rows to keep the accounts containing the
text in any column, click a header to sort (again to reverse), and use the
column picker to show the **E-mail** column. **Copy** puts the rows the table
shows, with their headers, on the clipboard; **Export CSV** writes them to a
file.

## Editing

Select a row and edit the fields on the right. Changes stay local until
**Save** — **Revert** discards them after asking, and the status line says
*unsaved changes* while there are any. **New** starts a blank account.
A reason the account cannot be saved yet (a missing display name, a malformed
e-mail, a username already taken) appears above the fields as you type, rather
than after a round trip to the server.

**Renaming** an account also moves its stored session token, so you stay signed
in. `user_default` and `guest` are built in and cannot be renamed or deleted.

## Passwords

**Password...** opens the strength-checked prompt: the new password and its
confirmation are shown as stars, and a bar rates length, lower case, upper case,
a digit and a special character. An empty password and two entries that differ
are refused. The new password is *staged*: it is applied when you press **Save**, and the status line tells you
one is waiting. Administrators are held to a stronger password than other
accounts.

Passwords are never stored on this machine — they are sent to the server, which
stores only a hash.

## Problems

- The table is empty: you are not signed in as an administrator. Use [Switch User](chisurf:tool/switch_user).
- The message above the fields says why the account cannot be saved yet: no name, a wrong e-mail address, or a user name that exists.

## Deleting

**Delete** asks before it removes the selected account, and only that one. The server refuses to delete an account that owns committed data, so that data
never becomes orphaned. An administrator is then offered a forced deletion,
which removes the account and leaves its data in place. The account ChiSurf is
currently using cannot be deleted at all — switch to another one first.

## Learn more

- Theory: [The measurement database: records, provenance and who may change them](/concepts/measurement_database.md)
- Guide: [The Settings window: one list, every settings panel](/guides/97_settings_hub.md)
- Manual: [ChiSurf Global Settings](/reference/settings.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `user_editor` |
| Menu path | not in the menus (opened from a hub or another tool); display name Setup → **User Editor** |
| Categories | Setup |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `user_editor` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Username | `user_id` | str |  |  | How the account is addressed. Changing it renames the account; built-in accounts cannot be renamed. |
| Display name | `display_name` | str |  |  | The name shown wherever the user appears. |
| E-mail | `email` | str |  |  | Optional contact address. |
| Role | `role` | choice |  | choices: `role_options` | The user's role. Pick one or type another; a role set by a different tool is kept as it is. |
| Affiliation | `affiliation` | str |  |  | Institution or company. |
| Department | `department` | str |  |  | Department or group. |
| Phone | `phone` | str |  |  | Optional contact number. |
| Website | `website` | str |  |  | Optional URL; must start with http:// or https://. |
| Address | `address` | str |  |  | Postal address. |
| Notes | `details` | str |  |  | Free-text notes about the account. |
| Administrator | `is_admin` | bool |  |  | Administrators may list, edit and delete users. The server refuses to remove the last one. |
| Allow sign-in without a password | `allow_autologin` | bool |  |  | Convenient on a single-user machine. Administrators may not use it. |

## Source

- Plugin package: `chisurf/plugins/core/user_editor/`
- Manifest: {src}`chisurf/plugins/core/user_editor/manifest.json`
- UI spec: {src}`chisurf/plugins/core/user_editor/gui/users.view.json`
- UI spec: {src}`chisurf/plugins/core/user_editor/gui/users_emtk.view.json`
