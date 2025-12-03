import json
import pandas as pd
import requests
import os
import re
from datetime import datetime
from typing import Dict, List, Any, Optional

class PowerBIParser:
    """Complete PowerBI scraper with raw query fetching and R bitset reconstruction"""
    
    def __init__(self, workspace_dir: str = "c:\\Workspace\\DataScraper"):
        self.workspace_dir = workspace_dir
        self.raw_response_file = os.path.join(workspace_dir, "raw_query_2_forbruk.json")
        self.output_file = os.path.join(workspace_dir, "statnett_r_bitset.csv")
        
        # PowerBI API configuration
        self.base_url = "https://wabi-north-europe-api.analysis.windows.net/public/reports/querydata?synchronous=true"
        self.headers = {
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
            'ActivityId': '60630537-8eab-4875-a8fc-daa0135bc566',
            'Cache-Control': 'no-cache',
            'Content-Type': 'application/json;charset=UTF-8',
            'Origin': 'https://app.powerbi.com',
            'Referer': 'https://app.powerbi.com',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0',
            'X-PowerBI-ResourceKey': 'e5d2cb44-3eaf-48d4-a4a0-2328c138ebff',
        }
        
        # Column mapping for European format
        self.column_names = [
            'Saksnr.', 'Type søknad', 'Næringstype', 'Registrert', 'Kontaktperson',
            'Navn søker', 'Område for tilknytning', 'Søkt tilknytningsdato',
            'Stasjon for tilknytning i transmisjonsnettet', 'Eier/utbygger av produksjonsanlegg',
            'Elområde i kraftsystemet', 'Reservert kapasitet (MW)'
        ]
    
    def fetch_raw_query(self, force_refresh: bool = False) -> bool:
        """Fetch raw PowerBI data from API"""
        if not force_refresh and os.path.exists(self.raw_response_file):
            print(f"✅ Using existing raw data: {self.raw_response_file}")
            return True
            
        print("🔄 Fetching fresh data from PowerBI API...")
        
        # Load query payload
        payload_file = os.path.join(self.workspace_dir, "payload_forbruk.json") #2
        if not os.path.exists(payload_file):
            print(f"❌ Payload file not found: {payload_file}")
            return False
            
        with open(payload_file, 'r', encoding='utf-8') as f:
            payload = json.load(f)
        
        try:
            response = requests.post(self.base_url, headers=self.headers, json=payload, timeout=60)
            response.raise_for_status()
            
            # Save raw response
            with open(self.raw_response_file, 'w', encoding='utf-8') as f:
                json.dump(response.json(), f, indent=2, ensure_ascii=False)
            
            print(f"✅ Raw data saved: {self.raw_response_file}")
            return True
            
        except Exception as e:
            print(f"❌ API request failed: {e}")
            return False
    
    def is_bit_set_for_index(self, index: int, bitset: int) -> bool:
        """Check if bit is set at given index"""
        return (bitset >> index) & 1 == 1
    
    def reconstruct_arrays_correct(self, schema: List[Dict], rows: List[Dict], value_dicts: Dict[str, List]) -> List[List[Any]]:
        """
        Reconstruct arrays using CORRECT R bitset logic:
        - R bitset: copy previous values 
        - Ø bitset: set null values
        - Otherwise: take next value from C array
        """
        num_columns = len(schema)
        prev_row = [None] * num_columns
        reconstructed_rows = []
        
        print(f"🔧 Reconstructing {len(rows)} rows with {num_columns} columns...")
        
        for row_idx, row in enumerate(rows):
            current_row = [None] * num_columns
            c_values = row.get("C", [])
            r_bitset = row.get("R", 0)
            null_bitset = row.get("Ø", 0)
            
            c_index = 0  # Index for iterating through C values
            
            for col_idx in range(num_columns):
                if self.is_bit_set_for_index(col_idx, r_bitset):
                    # Copy from previous row
                    current_row[col_idx] = prev_row[col_idx]
                elif self.is_bit_set_for_index(col_idx, null_bitset):
                    # Set to null
                    current_row[col_idx] = None
                else:
                    # Take next value from C array
                    if c_index < len(c_values):
                        current_row[col_idx] = c_values[c_index]
                        c_index += 1
                    else:
                        # No more C values, set to None
                        current_row[col_idx] = None
            
            # Update previous row for next iteration
            prev_row = current_row.copy()
            reconstructed_rows.append(current_row)
        
        return reconstructed_rows
    
    def decode_value(self, raw_val: Any, col_idx: int, schema: List[Dict], value_dicts: Dict[str, List]) -> str:
        """Decode a single value using schema and value dicts"""
        if raw_val is None:
            return ""
        
        # Get column schema
        if col_idx < len(schema):
            col_schema = schema[col_idx]
            dict_name = col_schema.get("DN")
            
            # Try dictionary lookup
            if dict_name and dict_name in value_dicts:
                if isinstance(raw_val, int) and 0 <= raw_val < len(value_dicts[dict_name]):
                    return value_dicts[dict_name][raw_val]
        
        # Handle timestamps
        if isinstance(raw_val, (int, float)) and raw_val > 1000000000000:
            try:
                dt = datetime.fromtimestamp(raw_val / 1000)
                return dt.strftime("%d.%m.%Y")
            except:
                pass
        
        # Handle numbers with European formatting
        if isinstance(raw_val, (int, float)):
            return str(raw_val).replace('.', ',')
        
        return str(raw_val)
    
    def extract_data(self) -> List[Dict[str, Any]]:
        """Extract data using correct R bitset reconstruction"""
        print("=== EXTRACTING DATA WITH R BITSET RECONSTRUCTION ===")
        
        # Load raw data
        with open(self.raw_response_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        root = data["results"][0]["result"]["data"]
        dsr = root["dsr"]
        ds0 = dsr["DS"][0]
        
        # Collect ValueDicts
        value_dicts = {}
        if "ValueDicts" in ds0:
            value_dicts.update(ds0["ValueDicts"])
        for ph in ds0.get("PH", []):
            if "ValueDicts" in ph:
                value_dicts.update(ph["ValueDicts"])
        if "ValueDicts" in dsr:
            value_dicts.update(dsr["ValueDicts"])
        
        # Find DM1 data
        dm_data = None
        for ph in ds0.get("PH", []):
            if "DM1" in ph:
                dm_data = ph["DM1"]
                break
        
        rows = dm_data
        schema = rows[0]["S"]
        
        print(f"📊 Schema: {len(schema)} columns")
        
        # Apply correct R bitset reconstruction
        reconstructed_rows = self.reconstruct_arrays_correct(schema, rows, value_dicts)
        
        # Convert to records
        records = []
        column_mapping = {
            0: 'Næringstype',           # G0 -> D0
            1: 'Registrert',            # G1 -> timestamp
            2: 'Type søknad',           # G2 -> D1 
            3: 'Kontaktperson',         # G3 -> D2
            4: 'Område for tilknytning', # G4 -> D3
            5: 'Stasjon for tilknytning i transmisjonsnettet', # G5 -> D4
            6: 'Søkt tilknytningsdato', # G6 -> timestamp
            7: 'Eier/utbygger av produksjonsanlegg', # G7 -> D5
            8: 'Navn søker',            # G8 -> D6
            9: 'Saksnr.',              # G9 -> D7
            10: 'Elområde i kraftsystemet', # G10 -> D8
            11: 'Reservert kapasitet (MW)'  # M0 -> direct number
        }
        
        for row_idx, row_values in enumerate(reconstructed_rows):
            record = {col: "" for col in self.column_names}
            
            for col_idx, raw_val in enumerate(row_values):
                if col_idx in column_mapping:
                    col_name = column_mapping[col_idx]
                    decoded_val = self.decode_value(raw_val, col_idx, schema, value_dicts)
                    record[col_name] = decoded_val
            
            records.append(record)
        
        return records
    
    def save_to_csv(self, records: List[Dict[str, Any]]) -> None:
        """Save records to European CSV format"""
        print(f"💾 Saving {len(records)} records to: {self.output_file}")
        
        df = pd.DataFrame(records)
        df = df[self.column_names]  # Ensure correct column order
        df.to_csv(self.output_file, sep=';', index=False, encoding='utf-8')
        print(f"✅ Saved to {self.output_file}")
    
    def run(self, fetch_fresh: bool = False) -> None:
        """Main execution"""
        try:
            print("=== STATNETT POWERBI SCRAPER ===")
            
            # Fetch or load raw data
            if not self.fetch_raw_query(force_refresh=fetch_fresh):
                print("❌ Failed to get raw data")
                return
            
            # Extract data using R bitset reconstruction
            records = self.extract_data()
            
            # Save results
            self.save_to_csv(records)
            
            # Summary
            complete_records = sum(1 for r in records if r.get('Næringstype') and r['Næringstype'] != '')
            capacity_records = sum(1 for r in records if r.get('Reservert kapasitet (MW)') and r['Reservert kapasitet (MW)'] != '')
            
            print(f"\\n=== EXTRACTION COMPLETE ===")
            print(f"📊 Total records: {len(records)}")
            print(f"🏢 Business types: {complete_records} ({complete_records/len(records)*100:.1f}%)")
            print(f"⚡ Capacities: {capacity_records} ({capacity_records/len(records)*100:.1f}%)")
            print(f"🎯 Ready for grid capacity analysis!")
            
        except Exception as e:
            print(f"❌ ERROR: {e}")
            import traceback
            traceback.print_exc()

def main():
    """Entry point with command line options"""
    import sys
    
    parser = PowerBIParser()
    
    # Check for --fresh flag
    fetch_fresh = '--fresh' in sys.argv or '-f' in sys.argv
    
    if fetch_fresh:
        print("🔄 Fresh data requested...")
    
    parser.run(fetch_fresh=fetch_fresh)
    
    print("\\n💡 Usage:")
    print("  python main.py        # Use cached data")
    print("  python main.py --fresh # Fetch fresh data from API")

if __name__ == "__main__":
    main()