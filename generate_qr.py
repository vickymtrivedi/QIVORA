import qrcode

website_url = "http://10.240.169.88:5000"

qr = qrcode.make(website_url)

qr.save("qivora_qr.png")

print("QIVORA Mobile QR Code Generated Successfully!")