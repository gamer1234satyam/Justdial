import json
import csv
import re
import requests
import io
from flask import Flask, request, jsonify

app = Flask(__name__)

@app.after_request
def add_developer_credit(response):
    if response.content_type and "application/json" in response.content_type:
        try:
            data = response.get_json()
            if isinstance(data, dict):
                data["developer"] = "@cyberrax"
                response.set_data(json.dumps(data))
        except Exception:
            pass
    return response


# Google Drive File ID
FILE_ID = '1DDlbIAgxaq3z-YlUJz7QxfdaojgNRigi'

# In-Memory Dictionary (Fastest Search)
data_index = {}

def clean_phone(phone):
    """Normalize phone number: +91, 91, etc. hatane ke liye"""
    if not phone: return None
    nums = re.sub(r'\D', '', str(phone)) # Sirf numbers nikalein
    if len(nums) >= 10:
        return nums[-10:] # Last ke 10 digits hi index karein
    return nums

def download_and_index():
    global data_index
    print("Connecting to Google Drive (Bypassing Virus Warning)...")
    
    # Direct UserContent URL jo large files ke liye use hota hai
    # confirm=t se 'Download anyway' wala screen bypass hota hai
    url = f"https://drive.usercontent.google.com/download?id={FILE_ID}&export=download&confirm=t"
    
    try:
        # Stream=True zaroori hai 300MB file ke liye
        response = requests.get(url, stream=True)
        response.raise_for_status() # Check if download started

        print("File stream start ho gaya hai. Indexing shuru...")

        # Binary stream ko text mein convert karna taaki CSV reader padh sake
        # decode_unicode=True handle karega encoding
        lines = (line.decode('utf-8-sig') for line in response.iter_lines())
        
        reader = csv.DictReader(lines)
        
        count = 0
        for row in reader:
            # Aapki CSV ka header 'Mobile##' hai
            # Row header check karein agar error aaye
            raw_mobile = row.get('Mobile##', '')
            mobile_key = clean_phone(raw_mobile)
            
            if mobile_key:
                if mobile_key not in data_index:
                    data_index[mobile_key] = []
                data_index[mobile_key].append(row)
                count += 1
                
                # Progress update
                if count % 100000 == 0:
                    print(f"Loaded {count} records...")

        if count > 0:
            print(f"SUCCESS: Total {count} records memory mein load ho gaye hain!")
        else:
            # Agar ab bhi 0 aaye toh header check karein
            print("ERROR: Records load nahi hue. Check CSV Headers.")
            
    except Exception as e:
        print(f"Fatal Error during loading: {e}")

# Server start hone se pehle data load karein
download_and_index()

@app.route('/search', methods=['GET'])
def search():
    query = request.args.get('phone', '')
    if not query:
        return jsonify({"status": "error", "message": "Phone number missing"}), 400

    # User input ko normalize karein (+9199..., 9199..., 99...) sab handle honge
    target = clean_phone(query)
    
    # Dictionary lookup (Instant speed)
    results = data_index.get(target, [])

    if results:
        return jsonify({
            "status": "success",
            "query": query,
            "cleaned": target,
            "count": len(results),
            "data": results
        })
    else:
        return jsonify({
            "status": "not_found",
            "message": "Koi record nahi mila",
            "cleaned": target
        }), 404

if __name__ == '__main__':
    # Flask ko bina debug mode ke chalayein jab large data ho
    app.run(host='0.0.0.0', port=5000, debug=False)