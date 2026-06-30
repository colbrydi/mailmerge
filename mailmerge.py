# Importing necessary modules
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
import os
import subprocess
import getpass
import markdown
from IPython.display import HTML, display
import pandas as pd
import math
import time
from datetime import datetime
from pathlib import Path, PurePath
import re


def _to_bool(value):
    """
    Convert common string and numeric values into a boolean.
    """
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {'1', 'true', 't', 'yes', 'y', 'on'}


def init_smtp_config(
    host='smtp.egr.msu.edu',
    port=25,
    username='',
    password='',
    password_command='',
    prompt_password=False,
    starttls=False,
    use_ssl=False,
    timeout=30,
):
    """
    Build an SMTP configuration dictionary.

    Parameters:
    - host (str): SMTP server hostname.
    - port (int): SMTP server port.
    - username (str): Optional SMTP username. Leave blank for no-auth relays.
    - password (str): Optional SMTP password.
    - password_command (str): Optional shell command that returns password on stdout.
    - prompt_password (bool): Prompt securely for password at send time if needed.
    - starttls (bool): Use STARTTLS after connecting.
    - use_ssl (bool): Use SMTP over SSL (SMTPS) when connecting.
    - timeout (int): Socket timeout in seconds.

    Returns:
    - dict: SMTP settings dictionary suitable for sendmessages/sendmail.
    """
    return {
        'host': host,
        'port': int(port),
        'username': username,
        'password': password,
        'password_command': password_command,
        'prompt_password': bool(prompt_password),
        'starttls': bool(starttls),
        'use_ssl': bool(use_ssl),
        'timeout': int(timeout),
    }


def _password_from_command(password_command):
    """
    Run a command and return its stdout as a password string.
    """
    if not password_command:
        return ''

    try:
        result = subprocess.run(
            password_command,
            shell=True,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        raise RuntimeError('Unable to read SMTP password from password command') from exc
    return result.stdout.strip()


def smtp_config_from_env(prefix='MAILMERGE_SMTP_'):
    """
    Build SMTP configuration from environment variables.

    Supported variables:
    - {prefix}HOST
    - {prefix}PORT
    - {prefix}USERNAME
    - {prefix}PASSWORD
    - {prefix}PASSWORD_COMMAND
    - {prefix}PROMPT_PASSWORD
    - {prefix}STARTTLS
    - {prefix}USE_SSL
    - {prefix}TIMEOUT

    Returns:
    - dict: SMTP settings dictionary.
    """
    host = os.getenv(f'{prefix}HOST', 'smtp.egr.msu.edu')
    use_ssl = _to_bool(os.getenv(f'{prefix}USE_SSL', 'false'))
    default_port = 465 if use_ssl else 25
    password = os.getenv(f'{prefix}PASSWORD', '')
    password_command = os.getenv(f'{prefix}PASSWORD_COMMAND', '')
    prompt_password = _to_bool(os.getenv(f'{prefix}PROMPT_PASSWORD', 'false'))

    return init_smtp_config(
        host=host,
        port=int(os.getenv(f'{prefix}PORT', default_port)),
        username=os.getenv(f'{prefix}USERNAME', ''),
        password=password,
        password_command=password_command,
        prompt_password=prompt_password,
        starttls=_to_bool(os.getenv(f'{prefix}STARTTLS', 'false')),
        use_ssl=use_ssl,
        timeout=int(os.getenv(f'{prefix}TIMEOUT', 30)),
    )


def _open_smtp_connection(server):
    """
    Open an SMTP connection using a hostname or configuration dictionary.

    Parameters:
    - server (str | dict): Hostname string or SMTP config dictionary.

    Returns:
    - smtplib.SMTP: Open SMTP connection.
    """
    if isinstance(server, str):
        return smtplib.SMTP(server)

    if not isinstance(server, dict):
        raise TypeError('server must be a hostname string, config dictionary, or smtplib.SMTP instance')

    host = server.get('host', 'smtp.egr.msu.edu')
    use_ssl = _to_bool(server.get('use_ssl', False))
    starttls = _to_bool(server.get('starttls', False))
    port = int(server.get('port', 465 if use_ssl else 25))
    timeout = int(server.get('timeout', 30))

    if use_ssl:
        smtp = smtplib.SMTP_SSL(host=host, port=port, timeout=timeout)
    else:
        smtp = smtplib.SMTP(host=host, port=port, timeout=timeout)
        if starttls:
            smtp.starttls()

    username = server.get('username', '')
    if username:
        password = server.get('password', '')
        password_command = server.get('password_command', '')
        if password == '' and password_command:
            try:
                password = _password_from_command(password_command)
            except RuntimeError:
                if not _to_bool(server.get('prompt_password', False)):
                    raise
        if password == '' and _to_bool(server.get('prompt_password', False)):
            password = getpass.getpass(f'SMTP password for {username}: ')
        smtp.login(username, password)
    return smtp


def _coerce_smtp_connection(server):
    """
    Normalize an SMTP input into a connection object.

    Parameters:
    - server (str | dict | smtplib.SMTP): SMTP connection settings.

    Returns:
    - tuple[smtplib.SMTP, bool]: (connection, created_here)
    """
    if isinstance(server, smtplib.SMTP):
        return server, False
    return _open_smtp_connection(server), True


def outlookcontacts2df(textstring, deliminator="\n"):
    """
    Convert a string containing Outlook contacts to a pandas DataFrame.

    Parameters:
    - textstring (str): Input string containing Outlook contacts.
    - deliminator (str): Delimiter used to split the input string.

    Returns:
    - pd.DataFrame: DataFrame containing parsed Outlook contacts.
    """
    df = pd.DataFrame()
    mylist = textstring.split(deliminator)
    for row in mylist:
        entry = dict()
        if ',' in row:
            rowlist = row.split(',')
            entry['Last'] = rowlist[0].strip()
            entry['First'] = rowlist[1].split('<')[0].strip()
        else:
            rowlist = row.split(' ')
            entry['First'] = rowlist[0].strip()
            entry['Last'] = rowlist[1].strip()
        entry['Email'] = row.split('<')[1][:-1].strip()
        df = pd.concat([df, pd.DataFrame([entry])], ignore_index=True)
    df = df.drop_duplicates('Email')
    df.sort_values('First', inplace=True)
    return df


def send_check():
    """
    Check if the user wants to send the email and return a boolean value.

    Returns:
    - bool: True if the user wants to send the email, False otherwise.
    """
    sendtest = True
    x = input('Type "SEND" (without the quotes) to send the message:')
    if x == "SEND":
        sendtest = False

    if sendtest:
        print("TESTING Only, Emails will NOT be sent")
    else:
        for i in range(0, 20):
            print("WARNING, DANGER!!!!, IF you continue, Emails will be Sent")
    return sendtest


def init_message(Subject='', Cc='', Bcc='', To='', From='', Message=''):
    """
    Initialize a message template.

    Parameters:
    - Subject (str): Subject of the email.
    - Cc (str): CC field of the email.
    - Bcc (str): BCC field of the email.
    - To (str): Recipient(s) of the email.
    - From (str): Sender of the email.
    - Message (str): Body of the email.

    Returns:
    - dict: Dictionary containing the message template.
    """
    template = dict()
    template['Subject'] = Subject
    template['Cc'] = Cc
    template['Bcc'] = Bcc
    template['To'] = To
    template['From'] = From
    template['Reply-to'] = ''
    template['Attachments'] = ''
    template['Message'] = Message
    return template


def tabs2df(data):
    """
    Convert tab-delimited data to a pandas DataFrame.

    Parameters:
    - data (str): Tab-delimited data.

    Returns:
    - pd.DataFrame: DataFrame containing parsed data.
    """
    stringList = data.split('\n')
    columns = stringList[0].split('\t')
    stringList = stringList[1:]
    df = pd.DataFrame([data.split('\t') for data in stringList], columns=columns)
    return df


def preview(template, df, test=True):
    """
    Preview the email messages without sending.

    Parameters:
    - template (dict): Message template.
    - df (pd.DataFrame): DataFrame containing email data.
    - test (bool): Whether to perform a test preview without sending.

    Returns:
    - None
    """
    sendmessages(template, df, sendtest=test)


def loopsend(template, df, maxsend=750, start=0, duration=(60*60)+10, server='smtp.egr.msu.edu', test=True):
    """
    Send email messages in a loop to overcome maxsend limits.

    Parameters:
    - template (dict): Message template.
    - df (pd.DataFrame): DataFrame containing email data.
    - maxsend (int): Maximum number of emails to send in each iteration.
    - start (int): Starting index in the DataFrame.
    - duration (int): Time interval between iterations in seconds.
    - server (str | dict | smtplib.SMTP): SMTP server hostname, config dictionary, or open SMTP connection.
    - test (bool): Whether to perform a test run without sending.

    Returns:
    - None
    """
    while start <= len(df):
        end = start + maxsend
        if end > len(df):
            end = len(df)
        print(f"From {start} to {end} of {len(df)}")
        block = df.iloc[start:end, :]
        sendmessages(template, block, server=server, sendtest=test)
        print(f"Just Finished {start}-{end} of {len(df)}, Sleeping for {duration} seconds starting {datetime.now()}")
        if not end > len(df):
            print(f"Sleeping {duration} seconds")
            time.sleep(duration)
        start = end


def sendmail(new_message, server='smtp.egr.msu.edu', test=True):
    """
    Send an email message.

    Parameters:
    - new_message (dict): Dictionary containing email message details.
    - server (str | dict | smtplib.SMTP): SMTP server hostname, config dictionary, or open SMTP connection.
    - test (bool): Whether to perform a test run without sending.

    Returns:
    - None
    """
    new_message['MD_message'] = markdown.markdown(new_message['Message'])

    msg = MIMEMultipart('alternative')
    part1 = MIMEText(new_message['Message'], 'plain')
    part2 = MIMEText(new_message['MD_message'], 'html')
    msg['Subject'] = new_message['Subject']
    msg['From'] = new_message['From']
    msg['To'] = new_message['To']
    msg.attach(part1)
    msg.attach(part2)

    rcpt = new_message['To'].split(",")

    if new_message['Reply-to']:
        msg['Reply-to'] = new_message['Reply-to']
    
    if new_message['Cc']:
        rcpt = new_message['Cc'].split(",") + rcpt
        msg['Cc'] = new_message['Cc']
    if new_message['Bcc']:
        rcpt = new_message['Bcc'].split(",") + rcpt
        msg['Bcc'] = new_message['Bcc']

    if new_message['Attachments'] == '':
        files = []
    else:
        files = new_message['Attachments'].split(',')

    for file in files:
        path = Path(file.strip())
        if path.is_file():
            with open(path, "rb") as f:
                attach = MIMEApplication(f.read(), _subtype="pdf")
                attach.add_header('Content-Disposition', 'attachment', filename=str(PurePath(file).name))
            msg.attach(attach)
        else:
            if test:
                print(f'ERROR: File {file} not found!')
            else:
                raise Exception(f'ERROR: File {file} not found!')

    if test:
        print('To:', new_message['To'])
        print('From:', new_message['From'])
        if new_message['Reply-to']:
            print('Reply-to:', new_message['Reply-to'])
        if new_message['Cc']:
            print('CC:', new_message['Cc'])
        if new_message['Bcc']:
            print('BCC:', new_message['Bcc'])
        print('Subject:', new_message['Subject'])
        print('Attachments:', new_message['Attachments'])
        display(HTML(new_message['MD_message']))
    else:
        try:
            # Send the message via engineering SMTP server.
            print('Connecting to SMTP and sending message to', new_message['To'])
            server, created_here = _coerce_smtp_connection(server)

            server.sendmail(new_message['From'], rcpt, msg.as_string())
            if created_here:
                server.quit()

        except smtplib.SMTPException:
            print("Error: unable to send email to", new_message['To'])


def applyTags(template, row):
    """
    Apply values from a pandas series to a template dictionary.

    Parameters:
    - template (dict): Message template.
    - row (pd.Series): Pandas series containing values to be applied to the template.

    Returns:
    - dict: Modified message dictionary with applied values.
    """
    new_message = template.copy()
    for component in new_message:
        for j, tag in enumerate(list(row.index)):
            if f"<<{tag}>>" in new_message[component]:
                new_message[component] = new_message[component].replace(f"<<{tag}>>", f"{row[tag]}")
        if "<<" in new_message[component]:
            tags = re.findall('<<.*>>', new_message[component])
            if tags:
                raise Exception(f"ERROR: tags {tags} still found in {component}")
    return new_message


def sendmessages(template, df, server='smtp.egr.msu.edu', sendtest=""):
    """
    Send email messages using a template and DataFrame.

    Parameters:
    - template (dict): Message template.
    - df (pd.DataFrame): DataFrame containing email data.
    - server (str | dict | smtplib.SMTP): SMTP server hostname, config dictionary, or open SMTP connection.
    - sendtest (str): String for testing purposes.

    Returns:
    - None
    """
    if sendtest == "":
        sendtest = send_check()

    smtp_server = None
    created_here = False
    if not sendtest:
        smtp_server, created_here = _coerce_smtp_connection(server)

    tags = list(df.columns)  # Using columns as tags
    emailcount = 0
    for index, dfrow in df.iterrows():
        emailcount = emailcount + 1
        new_message = template.copy()
        print("========================================================================")

        for component in new_message:
            for j, tag in enumerate(tags):
                new_message[component] = new_message[component].replace(f'<<{tag}>>', f"{dfrow[tag]}")
            if "<<" in new_message[component]:
                tags = re.findall('<<.*>>', new_message[component])
                raise Exception(f"ERROR: tags {tags} still found in {component}")
        sendmail(new_message, server=smtp_server if smtp_server else server, test=sendtest)

    if smtp_server is not None and created_here:
        smtp_server.quit()


def makepdf(new_message, filename=''):
    """
    Create a PDF file from an email message.

    Parameters:
    - new_message (dict): Dictionary containing email message details.
    - filename (str): Name of the PDF file to be created.

    Returns:
    - None
    """
    from xhtml2pdf import pisa

    new_message['MD_message'] = markdown.markdown(new_message['Message'])

    # open output file for writing (truncated binary)
    result_FID = open(filename, "w+b")

    # convert HTML to PDF
    pisa_status = pisa.CreatePDF(new_message['MD_message'], dest=result_FID)

    # close output file
    result_FID.close()  # close output file


def makePDFs(template, df, folder='./'):
    """
    Create PDF files from email messages.

    Parameters:
    - template (dict): Message template.
    - df (pd.DataFrame): DataFrame containing email data.
    - folder (str): Folder path to save the PDF files.

    Returns:
    - None
    """
    emailcount = 0
    for index, row in df.iterrows():
        emailcount = emailcount + 1
        new_message = applyTags(template, row)
        print("========================================================================")
        file = f"{folder}{new_message['Filename']}"
        print(file)
        makepdf(new_message, filename=file)
