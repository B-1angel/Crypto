# Full Flask app code goes here
from flask import Flask, render_template, request, send_file
import pandas as pd
import requests
from io import BytesIO
from datetime import datetime
import os

app = Flask(__name__)

WALLETS = {
    "BTC": "bc1qjfkhys9gafvt8v6lzx2pu33q4tl0cyfpcq5zs3",
    "ETH": "0x9f82B368a013fd2dda20C8dfB64f8cB34b516Aa5",
    "USDT": "TXsanVziJUg3oq5DFo7kvASrAwAqcT6Jo5"
}

LOG_FILE = "report_log.csv"

def verify_btc_payment(address):
    try:
        url = f"https://api.blockcypher.com/v1/btc/main/addrs/{address}"
        resp = requests.get(url).json()
        for tx in resp.get("txrefs", []):
            if tx["tx_input_n"] == -1 and tx["value"] > 0:
                return True
        return False
    except:
        return False

def verify_eth_payment(address):
    try:
        url = f"https://api.etherscan.io/api?module=account&action=txlist&address={address}&sort=desc"
        resp = requests.get(url).json()
        if resp["status"] == "1":
            for tx in resp["result"]:
                if tx["to"].lower() == address.lower() and int(tx["value"]) > 0:
                    return True
        return False
    except:
        return False

def verify_usdt_payment(address):
    # Placeholder for USDT verification
    return True

def generate_report(file, paid=False):
    if file.filename.endswith(".csv"):
        data = pd.read_csv(file)
    else:
        data = pd.read_excel(file)
    total_sales = (data['Quantity']*data['Price']).sum()
    total_items = data['Quantity'].sum()
    result = f"Total Sales: ${total_sales:.2f}\nTotal Items Sold: {total_items}"
    if paid:
        low_stock = data[data['Quantity']<5]
        top_items = data.groupby('Item')['Quantity'].sum().sort_values(ascending=False).head(5)
        result += "\n\nLow Stock Items (<5 units):\n" + "\n".join(low_stock['Item'].astype(str))
        result += "\n\nTop-Selling Items:\n" + "\n".join([f'{item}: {qty}' for item, qty in top_items.items()])
    output = BytesIO()
    data.to_excel(output, index=False)
    output.seek(0)
    return result, output

def log_report(timestamp, crypto, paid):
    log_exists = os.path.isfile(LOG_FILE)
    df = pd.DataFrame([[timestamp, crypto, paid]], columns=["Timestamp","Crypto","Paid"])
    if log_exists:
        df.to_csv(LOG_FILE, mode='a', header=False, index=False)
    else:
        df.to_csv(LOG_FILE, index=False)

@app.route('/', methods=['GET','POST'])
def index():
    result = ""
    file_data = None
    download_ready = False
    paid = False
    if request.method=='POST':
        file = request.files.get('file')
        selected_crypto = request.form.get('crypto')
        if not file or not selected_crypto:
            result = "Please upload file and select crypto."
        else:
            if selected_crypto=="BTC":
                paid=verify_btc_payment(WALLETS['BTC'])
            elif selected_crypto=="ETH":
                paid=verify_eth_payment(WALLETS['ETH'])
            elif selected_crypto=="USDT":
                paid=verify_usdt_payment(WALLETS['USDT'])
            result, file_data=generate_report(file, paid=paid)
            download_ready=True
            log_report(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), selected_crypto, paid)
    return render_template('index.html', wallets=WALLETS, result=result, download_ready=download_ready)

@app.route('/download', methods=['POST'])
def download():
    file=request.files.get('file')
    paid=request.form.get('paid')=='on'
    _, file_data=generate_report(file, paid=paid)
    return send_file(file_data, as_attachment=True, download_name="report.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.route('/dashboard')
def dashboard():
    if os.path.isfile(LOG_FILE):
        df=pd.read_csv(LOG_FILE)
        total_reports=len(df)
        total_paid=df[df['Paid']==True].groupby('Crypto').size().to_dict()
        recent=df.tail(10).to_dict(orient='records')
    else:
        total_reports=0
        total_paid={}
        recent=[]
    return render_template('dashboard.html', total_reports=total_reports, total_paid=total_paid, recent=recent)

if __name__=='__main__':
    app.run(debug=True)
