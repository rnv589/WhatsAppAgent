import os
import requests
from dotenv import load_dotenv

load_dotenv()

EVOLUTION_API_URL = "http://localhost:8080"
GLOBAL_API_KEY = os.getenv("EVOLUTION_API_KEY", "my-super-secret-global-key")

def list_groups(instance_name):
    url = f"{EVOLUTION_API_URL}/group/fetchAll/{instance_name}"
    headers = {
        "apikey": GLOBAL_API_KEY
    }
    
    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            groups = response.json()
            print(f"Found {len(groups)} groups for instance '{instance_name}':\n")
            for group in groups:
                print(f"Name: {group.get('subject')}")
                print(f"JID:  {group.get('id')}")
                print("-" * 30)
        else:
            print(f"Error fetching groups: {response.status_code} - {response.text}")
    except Exception as e:
        print("Error connecting to Evolution API:", e)

if __name__ == "__main__":
    instance_name = input("Enter your WhatsApp instance name: ")
    list_groups(instance_name)
