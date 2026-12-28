# Switch User

Sign in to the database (MMFDB) with another account.

## Steps

1. Enter the [server](chisurf:tool/switch_user#server) and its port, or pick one under **Recent servers**. A server in the web is given with its `https` address and has no port.
2. Pick or type the [user](chisurf:tool/switch_user#user) and enter the [password](chisurf:tool/switch_user#password).
3. Choose [what is remembered](chisurf:tool/switch_user#autologin): the user name, and whether you are signed in automatically next time.
4. Press [Login](chisurf:tool/switch_user#login).

## Results

The window closes and ChiSurf works with the new account. The password is never stored. For the automatic sign-in, a token is kept in the password store of the operating system.

## Problems

- **Login Failed**: name or password is wrong, or the server cannot be reached. The old account stays signed in.
- *Settings Not Saved* or *Autologin Not Saved*: you are signed in, but the choice could not be stored for the next start.
- Your account does not exist yet: an administrator creates it with the [User Editor](chisurf:tool/user_editor).

## Learn more

- Theory: [The application shell: settings, interface, account and help](docs/concepts/application_shell.md)
- Guide: [Working in the shell: interface, account, calculators and wizards](docs/guides/105_application_shell.md)
