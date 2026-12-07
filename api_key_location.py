import requests
import pandas as pd

# Your EIA API key stored universally
API_KEY = "QG8bCRCdDdp7rcRWf6NhNhJjbtk7rT6tFrdWBkDr"

# Function to get weekly US oil inventory from the EIA
def get_inventory_data():
    url = f"https://api.eia.gov/v2/petroleum/stoc/wstk/data/?api_key={API_KEY}&frequency=weekly&data[0]=value&facets[series][]=WCESTUS1&sort[0][column]=period&sort[0][direction]=desc&length=52"
    
    response = requests.get(url)
    raw_data = response.json()
    
    rows = raw_data["response"]["data"]
    dates = []
    stocks = []
    
    for row in rows:
        dates.append(row["period"])
        stocks.append(float(row["value"]))
        
    inv_table = pd.DataFrame()
    inv_table["Date"] = pd.to_datetime(dates)
    inv_table["Inventory"] = stocks
    inv_table = inv_table.sort_values("Date")
    
    return inv_table