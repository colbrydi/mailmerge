
# Import smtplib for the actual sending function
import smtplib

# Import the email modules we'll need
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import markdown
from IPython.core.display import HTML,display
import pandas as pd

def init_message(Subject='', Cc='', Bcc='', To='', From=''):
    template=dict()
    template['Subject']=''
    template['Cc']=''
    template['Bcc']=''
    template['To']=''
    template['From']=''    
    return template

def tabs2df(data):
    stringList = data.split('\n')
    headers = ['First', 'Last', 'Email', 'Student', 'Student Email']
    tags = []
    df = pd.DataFrame([data.split('\t') for data in stringList], columns=headers)
    df = df.drop(0)
    return df


def preview(template, df, test=True):
    sendmessages(template, df, test=test)


def sendmessages(template, df, server='smtp.egr.msu.edu', test = True):
    
    tags = list(df.columns) # Using columns as tags
    
    s = smtplib.SMTP(server)
    
    emailcount=0
    for index,dfrow in df.iterrows():
        new_message = template.copy()
        print("========================================================================")
        for j,tag in enumerate(tags):
            for component in new_message:
                new_message[component] = new_message[component].replace(f'<<{tag}>>', dfrow[tag])

        new_message['MD_message'] = markdown.markdown(new_message['Message'])

        emailcount=emailcount+1
        msg = MIMEMultipart('alternative')
        part1 = MIMEText(new_message['Message'], 'plain')
        part2 = MIMEText(new_message['MD_message'], 'html')
        msg['Subject'] = new_message['Subject']
        msg['From'] = new_message['From']
        msg['To'] = new_message['To']
        msg.attach(part1)
        msg.attach(part2)

        rcpt = new_message['To'].split(",")
        if new_message['Cc']:
            rcpt = new_message['Cc'].split(",") + rcpt
            msg['Cc'] = new_message['Cc']
        if new_message['Bcc']:
            rcpt = new_message['Bcc'].split(",") + rcpt
            msg['Bcc'] = new_message['Bcc']

        #TODO Add code to verify all << have been found
        #print(rcpt)
        if test:
            print('To:',new_message['To'])
            print('From:',new_message['From'])
            if new_message['Cc']:
                print('CC:',new_message['Cc'])
            if new_message['Bcc']:
                print('BCC:', new_message['Bcc'])
            print('Subject:', new_message['Subject'])
            display(HTML(new_message['MD_message']))
        else:
            try:
                # Send the message via engineering SMTP server.
                print('Connecting to SMTP and sending message to', new_message['To'])

                s.sendmail(new_message['From'], rcpt, msg.as_string())

            except SMTPException:
                print("Error: unable to send email to", new_message['To'])
    s.quit()


