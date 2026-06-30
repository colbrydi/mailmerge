<img alt="MailMerge logo with a cartoon computer laptop showing a dataframe and a icon of a merge with a panda reflected in the screan as the person typing. Image created by Catt Colbry" src="MailMerge.png" style="float:right" width=300px>

# Simple Mailmerge program

Written by Dirk Colbry

Welcome to Dirk's simple mailmerge program.  I use this to improve a lot of my email workflows from sending feedback to students to emailing different groups weekly reports.  I like that it just uses a pandas dataframe. Here are the basic steps to use the program.

1. Create a pandas dataframe with each row representing an email you want to send and each column representing the things you would like to be different in each email. Typically there is an Email Address column and maybe a Name column but you can add anything you want.
2. Create an eamil "template" using the library. THe template consists of some common email feilds. You want to fill out each feild as a string.  You include \<\<TAG\>\> syntax where the TAG is the name of a column in your pandas dataframe.  This is what will get replaced when you send each email.
3. Run the sendmail function using the template and the dataframe.  It is easy as that. 

This notebook shows you a basic template for how I use the tool. I highly recommend including the sendtest option so you can test and make sure everything is working before you actually send the email. 

## Cross-Platform SMTP (Linux, macOS, Windows)

The library now supports three SMTP patterns:

1. Existing no-auth relay (your current Linux workflow)
2. Authenticated SMTP with STARTTLS or SSL
3. Reusing an already-open `smtplib.SMTP` connection

If your machine has a trusted relay configured, you can keep using a host string:

```python
sendmessages(template, df, server='smtp.your-org.edu', sendtest='')
```

For broader portability, use environment variables and pass a config dictionary:

```python
from mailmerge import smtp_config_from_env, sendmessages

smtp_config = smtp_config_from_env()  # Reads MAILMERGE_SMTP_* variables
sendmessages(template, df, server=smtp_config, sendtest='')
```

Supported environment variables:

- `MAILMERGE_SMTP_HOST`
- `MAILMERGE_SMTP_PORT`
- `MAILMERGE_SMTP_USERNAME` (optional)
- `MAILMERGE_SMTP_PASSWORD` (optional)
- `MAILMERGE_SMTP_PASSWORD_COMMAND` (optional)
- `MAILMERGE_SMTP_PROMPT_PASSWORD` (`true`/`false`)
- `MAILMERGE_SMTP_STARTTLS` (`true`/`false`)
- `MAILMERGE_SMTP_USE_SSL` (`true`/`false`)
- `MAILMERGE_SMTP_TIMEOUT`

## Avoid Plaintext Passwords

You can run this tool without storing an SMTP password in `.env`.

Option 1: prompt for password each run.

```env
MAILMERGE_SMTP_USERNAME=your_username
MAILMERGE_SMTP_PROMPT_PASSWORD=true
MAILMERGE_SMTP_PASSWORD=
```

Option 2: read password from a command (for example macOS Keychain).

```env
MAILMERGE_SMTP_USERNAME=your_username
MAILMERGE_SMTP_PASSWORD_COMMAND="security find-generic-password -a your_username -s mailmerge-smtp -w"
MAILMERGE_SMTP_PASSWORD=
```

The code only asks for or loads the password at send time and does not require it to be committed to git.

### macOS Keychain Quick Start

This is the easiest no-plaintext setup on macOS.

1. Store SMTP password in Keychain (one-time):

```bash
security add-generic-password -a colbrydi -s mailmerge-smtp -w
```

2. Update `.env` to use Keychain lookup:

```env
MAILMERGE_SMTP_HOST=smtp.msu.edu
MAILMERGE_SMTP_PORT=587
MAILMERGE_SMTP_USERNAME=colbrydi
MAILMERGE_SMTP_STARTTLS=true
MAILMERGE_SMTP_USE_SSL=false
MAILMERGE_SMTP_TIMEOUT=30
MAILMERGE_SMTP_PASSWORD_COMMAND="security find-generic-password -a colbrydi -s mailmerge-smtp -w"
MAILMERGE_SMTP_PROMPT_PASSWORD=false
MAILMERGE_SMTP_PASSWORD=
```

3. Load env variables and run normally:

```bash
set -a
source .env
set +a
```

4. Optional verification command:

```bash
security find-generic-password -a colbrydi -s mailmerge-smtp -w >/dev/null && echo "Keychain entry found"
```

If you ever need to update the stored password, run the add command again and macOS will prompt to replace the existing item.

## Secret Safety Structure

To avoid accidentally publishing secrets:

1. Keep credentials in environment variables only (never in notebooks, scripts, or commits).
2. Use `.env.example` as a template and keep your real `.env` local.
3. Test with `sendtest` before any real send.
4. Rotate credentials immediately if you think they were exposed.

Copy `.env.example` to `.env` and fill in your own values.

## Quick Setup By Shell

Use one of the following approaches to load SMTP settings without hardcoding secrets.

### macOS / Linux (bash, zsh)

```bash
cp .env.example .env
# edit .env and set your real values

# Option A: export from the current shell
set -a
source .env
set +a
```

### Windows PowerShell

```powershell
Copy-Item .env.example .env
# edit .env and set your real values

Get-Content .env | ForEach-Object {
  if ($_ -match '^\s*#' -or $_ -match '^\s*$') { return }
  $name, $value = $_ -split '=', 2
  [System.Environment]::SetEnvironmentVariable($name, $value, 'Process')
}
```

### Python Usage (portable)

```python
import mailmerge as mm

smtp_config = mm.smtp_config_from_env()
mm.sendmessages(template, df, server=smtp_config, sendtest='')
```

## Automatic Notebook Output Clearing (On Commit)

This repository includes a pre-commit configuration that strips all Jupyter notebook outputs automatically before each commit.

Repository file:

- `.pre-commit-config.yaml`

One-time setup per machine:

```bash
python -m pip install pre-commit
pre-commit install
```

After setup, any commit will automatically clean outputs from `.ipynb` files.

Optional: run once across all files immediately:

```bash
pre-commit run --all-files
```

If a commit is blocked, just re-stage changed notebooks and commit again.

## Public GitHub Migration Checklist

Use this checklist before making the repository public.

1. Confirm secrets are not tracked:
	- `.env` and secret files are ignored in `.gitignore`.
	- Only `.env.example` is committed.
2. Scan your history and working tree for sensitive values:
	- server hostnames (if private)
	- usernames
	- passwords or API tokens
3. Make sure examples and notebooks contain placeholders only.
4. Rotate any credential that might have been exposed in the past.
5. Enable GitHub security features after publish:
	- Secret scanning
	- Dependabot alerts

Suggested publish flow:

```bash
git status
git add .
git commit -m "Prepare cross-platform SMTP and public-safe docs"

# Keep existing GitLab remote for backup/history
git remote rename origin gitlab-origin

# Add GitHub as the new primary remote
git remote add origin <your-github-url>
git push -u origin main

# Optional: keep pushing to both remotes
# git push gitlab-origin main
```


Please see the [Example.ipynb](Example.ipynb) file for detailed instructions and an example
