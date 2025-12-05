import json
import pandas as pd
import requests
import os
import glob
import subprocess
import sys
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
import argparse

class MultiQueryPowerBIParser:
    """Enhanced PowerBI scraper for multiple queries with dynamic processing"""
    
    def __init__(self, workspace_dir: str = "c:\\Workspace\\DataScraper"):
        self.workspace_dir = workspace_dir
        self.data_dir = os.path.join(workspace_dir, "data")
        self.output_dir = os.path.join(workspace_dir, "output")
        
        # Create directories
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Base PowerBI API URL
        self.base_url = "https://wabi-north-europe-api.analysis.windows.net/public/reports/querydata?synchronous=true"
        
        # Track errors for cURL update detection
        self.extraction_errors = []
    
    def discover_queries(self) -> List[Dict[str, Any]]:
        """Discover all query configurations from data folder (cURL files)"""
        queries = []
        
        # Look for bash cURL files
        curl_files = glob.glob(os.path.join(self.data_dir, "bash_cURL_*.txt"))
        
        for curl_file in curl_files:
            # Extract query name from filename
            filename = os.path.basename(curl_file)
            
            # Determine query type from filename
            query_info = self.parse_query_name(filename)
            
            queries.append({
                'name': query_info['name'],
                'segment': query_info['segment'],
                'data_type': query_info['data_type'],
                'curl_file': curl_file,
                'output_prefix': query_info['name']
            })
        
        return queries
    
    def check_curl_files_exist(self) -> Tuple[bool, List[str]]:
        """Check if required cURL files exist"""
        required_files = [
            "bash_cURL_queue_forbruk.txt",
            "bash_cURL_queue_produksjon.txt", 
            "bash_cURL_reservert_forbruk.txt",
            "bash_cURL_reservert_produksjon.txt"
        ]
        
        missing_files = []
        for filename in required_files:
            filepath = os.path.join(self.data_dir, filename)
            if not os.path.exists(filepath):
                missing_files.append(filename)
        
        return len(missing_files) == 0, missing_files
    
    def should_update_curls(self, force: bool = False) -> bool:
        """Determine if cURL files should be updated"""
        if force:
            return True
        
        # Check if files exist
        files_exist, missing_files = self.check_curl_files_exist()
        if not files_exist:
            print(f"WARNING: Missing cURL files: {', '.join(missing_files)}")
            return True
        
        # Check if we had extraction errors
        if self.extraction_errors:
            print(f"WARNING: Detected {len(self.extraction_errors)} extraction errors")
            return True
            
        return False
    
    def update_curl_files(self, mode: str = "both") -> bool:
        """Run the cURL extraction script to update files"""
        print("Updating cURL files...")
        
        try:
            # Build command
            extract_script = os.path.join(self.workspace_dir, "extract_curls.py")
            if not os.path.exists(extract_script):
                print("ERROR: extract_curls.py not found in workspace directory")
                return False
            
            cmd = [sys.executable, extract_script, "--headless", "--mode", mode]
            
            print(f"Running: {' '.join(cmd)}")
            
            # Run the extraction with proper encoding
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.workspace_dir, env=env, encoding='utf-8')
            
            if result.returncode == 0:
                print("SUCCESS: cURL files updated successfully!")
                return True
            else:
                print("ERROR: cURL update failed:")
                print(f"STDOUT: {result.stdout}")
                print(f"STDERR: {result.stderr}")
                return False
                
        except Exception as e:
            print(f"ERROR: Error updating cURL files: {e}")
            return False
    
    def prompt_curl_update(self) -> bool:
        """Ask user if they want to update cURL files"""
        print("\n" + "="*60)
        print("CURL UPDATE RECOMMENDED")
        print("="*60)
        print("The system detected issues that may require updated cURL files.")
        print("This will:")
        print("  - Launch browser automation")
        print("  - Extract fresh PowerBI queries")
        print("  - Update all cURL files")
        print("  - Take 2-3 minutes to complete")
        
        while True:
            choice = input("\nUpdate cURL files now? [y/n/auto]: ").lower().strip()
            if choice in ['y', 'yes']:
                return True
            elif choice in ['n', 'no']:
                print("Continuing with existing cURL files...")
                return False
            elif choice in ['a', 'auto']:
                print("Enabling auto-update mode...")
                return True
            else:
                print("Please enter 'y' (yes), 'n' (no), or 'auto'")

    def parse_query_name(self, filename: str) -> Dict[str, str]:
        """Parse query information from cURL filename"""
        filename_lower = filename.lower()
        
        # Determine segment
        if 'forbruk' in filename_lower:
            segment = 'Forbruk'
        elif 'produksjon' in filename_lower or 'production' in filename_lower:
            segment = 'Produksjon'
        else:
            segment = 'Unknown'
        
        # Determine data type
        if 'reservert' in filename_lower or 'reserved' in filename_lower:
            data_type = 'Reservert'
        elif 'queue' in filename_lower or 'kø' in filename_lower:
            data_type = 'Kapasitet i Kø'
        else:
            data_type = 'Unknown'
        
        # Create clean name
        name = f"{segment}_{data_type}".replace(' ', '_')
        
        return {
            'name': name,
            'segment': segment,
            'data_type': data_type
        }
    
    def parse_curl_file(self, curl_file: str) -> Tuple[Dict[str, str], Dict[str, Any]]:
        """Parse bash cURL file to extract headers and payload"""
        try:
            with open(curl_file, 'r', encoding='utf-8') as f:
                curl_content = f.read()
            
            headers = {}
            payload = {}
            
            # Extract headers using regex
            import re
            
            # Find all -H header entries
            header_pattern = r"-H ['\"]([^:]+):\s*([^'\"]+)['\"]"  
            header_matches = re.findall(header_pattern, curl_content)
            
            for key, value in header_matches:
                headers[key.strip()] = value.strip()
            
            # Extract payload (JSON data)  
            # Look for --data-raw with $'...' syntax (bash)
            data_match = re.search(r"--data-raw\s+\$'(.+)'", curl_content, re.DOTALL)
            if not data_match:
                # Try regular --data-raw patterns with quotes
                data_match = re.search(r"--data-raw\s+['\"]({.+})['\"]", curl_content, re.DOTALL)
            if not data_match:
                # Try unquoted JSON (new Windows format)
                data_match = re.search(r"--data-raw\s+({.+})", curl_content, re.DOTALL)
            if not data_match:
                # Try --data patterns
                data_match = re.search(r"--data\s+['\"]({.+})['\"]", curl_content, re.DOTALL)
            
            if data_match:
                try:
                    payload_str = data_match.group(1)
                    # Handle bash $'...' format - the payload is already JSON
                    if not payload_str.strip().startswith('{'):
                        # If it doesn't start with {, look for JSON within the string
                        json_match = re.search(r'({.+})', payload_str, re.DOTALL)
                        if json_match:
                            payload_str = json_match.group(1)
                    
                    # Special handling for CacheKey field that contains embedded JSON
                    # The issue is that CacheKey has unescaped JSON inside a JSON string
                    # We need to properly escape the quotes in the CacheKey field
                    
                    # Remove the problematic CacheKey field entirely as it's not essential
                    if '"CacheKey":"' in payload_str:
                        # Find the start and end of the CacheKey field
                        cache_start = payload_str.find('"CacheKey":"')
                        # Find the end by looking for the next field
                        cache_end = payload_str.find(',"QueryId":', cache_start)
                        if cache_end == -1:
                            cache_end = payload_str.find(',"ApplicationContext":', cache_start)
                        if cache_end == -1:
                            # If we can't find the end, look for closing of the Commands array
                            cache_end = payload_str.find('}],"cancelQueries":', cache_start)
                        
                        if cache_end != -1:
                            # Remove the entire CacheKey field
                            payload_str = payload_str[:cache_start] + payload_str[cache_end:]
                            # Clean up any double commas that might result
                            payload_str = payload_str.replace(',,', ',')
                            # Clean up trailing comma before closing brace
                            payload_str = re.sub(r',\s*}', '}', payload_str)
                    
                    # Handle bash $'...' format escaping issues
                    # Fix double-escaped quotes: \\\" -> \"
                    payload_str = payload_str.replace('\\\\"', '\\"')
                    # Fix escaped single quotes that break JSON: \' -> '  
                    payload_str = payload_str.replace("\\'", "'")
                    
                    # Handle double-quote escaped JSON from Playwright extraction
                    if payload_str.startswith('{\\"') and payload_str.count('\\"') > payload_str.count('"'):
                        # This is likely escaped JSON, unescape it
                        payload_str = payload_str.replace('\\"', '"')
                        print(f"DEBUG: Unescaped double-quote JSON payload")
                    
                    payload = json.loads(payload_str)
                    print(f"Successfully extracted JSON payload from {curl_file}")
                    
                except Exception as e:
                    print(f"WARNING: Failed to parse JSON payload from {curl_file}: {e}")
                    print(f"DEBUG: Payload preview: {payload_str[:200]}...")
                    # Save problematic payload to file for debugging  
                    debug_file = curl_file.replace('.txt', '_debug.json')
                    with open(debug_file, 'w', encoding='utf-8') as f:
                        f.write(payload_str)
                    print(f"Saved problematic payload to {debug_file} for debugging")
            else:
                print(f"DEBUG: No --data-raw or --data found in {curl_file}")
                # Debug: show part of the content
                print(f"Content preview: {curl_content[:500]}...")
            
            if not headers:
                print(f"WARNING: No headers found in {curl_file}, using defaults")
                headers = self.get_default_headers()
            
            if not payload:
                print(f"ERROR: No payload found in {curl_file}")
            
            return headers, payload
            
        except Exception as e:
            print(f"ERROR: Failed to parse cURL file {curl_file}: {e}")
            return self.get_default_headers(), {}
    
    def get_default_headers(self) -> Dict[str, str]:
        """Get default headers"""
        return {
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Cache-Control': 'no-cache',
            'Content-Type': 'application/json;charset=UTF-8',
            'Origin': 'https://app.powerbi.com',
            'Referer': 'https://app.powerbi.com',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        }
    
    def fetch_query_data(self, query_config: Dict[str, Any], force_refresh: bool = False, save_raw: bool = False) -> Optional[str]:
        """Fetch data for a single query using cURL file"""
        query_name = query_config['name']
        raw_response_file = os.path.join(self.output_dir, f"raw_{query_name}.json")
        
        if not force_refresh and os.path.exists(raw_response_file):
            print(f"Using cached data for {query_name}")
            return raw_response_file
        
        print(f"Fetching {query_name} from PowerBI API...")
        print(f"Using cURL file: {query_config['curl_file']}")
        
        try:
            # Parse cURL file
            headers, payload = self.parse_curl_file(query_config['curl_file'])
            
            if not payload:
                print(f"ERROR: No valid payload found for {query_name}")
                return None
            
            print(f"Extracted {len(headers)} headers and payload from cURL file")
            
            # Make request
            response = requests.post(self.base_url, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            
            # Save raw response conditionally
            response_data = response.json()
            with open(raw_response_file, 'w', encoding='utf-8') as f:
                json.dump(response_data, f, indent=2, ensure_ascii=False)
            
            if save_raw:
                print(f"Raw data saved: {raw_response_file}")
            else:
                print(f"Raw data cached temporarily: {raw_response_file}")
            return raw_response_file
            
        except requests.exceptions.RequestException as e:
            error_info = {
                'query_name': query_name,
                'error_type': 'API_REQUEST',
                'error': str(e),
                'curl_file': query_config['curl_file']
            }
            self.extraction_errors.append(error_info)
            print(f"ERROR: API request failed for {query_name}: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"   Status: {e.response.status_code}")
                print(f"   Response: {e.response.text[:200]}...")
            return None
        except Exception as e:
            error_info = {
                'query_name': query_name,
                'error_type': 'GENERAL',
                'error': str(e),
                'curl_file': query_config['curl_file']
            }
            self.extraction_errors.append(error_info)
            print(f"ERROR: Failed to fetch {query_name}: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def is_bit_set_for_index(self, index: int, bitset: int) -> bool:
        """Check if bit is set at given index"""
        return (bitset >> index) & 1 == 1
    
    def reconstruct_arrays_correct(self, schema: List[Dict], rows: List[Dict], value_dicts: Dict[str, List]) -> List[List[Any]]:
        """Reconstruct arrays using correct R bitset logic (based on test_pbi)"""
        length = len(schema)
        prev = None
        reconstructed_rows = []
        
        for item in rows:
            # Skip items that don't have 'C' (these are schema-only items)
            if "C" not in item:
                continue
                
            current = item["C"].copy()  # Make a copy to avoid modifying original
            
            # First row: handle null bitset and pad to correct length
            if prev is None:
                delete_bitset = item.get("Ø", 0)
                # Null out columns marked in Ø
                if delete_bitset:
                    if len(current) < length:
                        current.extend([None] * (length - len(current)))
                    for i in range(length):
                        if self.is_bit_set_for_index(i, delete_bitset):
                            current[i] = None
                # Pad to full length
                if len(current) < length:
                    current.extend([None] * (length - len(current)))
                prev = current
                reconstructed_rows.append(current)
                continue
            
            copy_bitset = item.get("R", 0)
            delete_bitset = item.get("Ø", 0)
            
            # Insert reused/null values at correct positions (key insight from test_pbi)
            if copy_bitset or delete_bitset:
                for i in range(length):
                    if self.is_bit_set_for_index(i, copy_bitset):
                        current.insert(i, prev[i])
                    elif self.is_bit_set_for_index(i, delete_bitset):
                        current.insert(i, None)
            
            # If still missing values, copy from previous row
            if len(current) < length:
                current.extend(prev[len(current):length])
            
            prev = current
            reconstructed_rows.append(current)
        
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
    
    def discover_columns_from_schema(self, data: Dict, dm_data: List[Dict]) -> List[str]:
        """Discover column names from DM1 schema and map to descriptor properly"""
        try:
            # Get the descriptor select items
            descriptor = data["results"][0]["result"]["data"]["descriptor"]
            select_items = descriptor.get("Select", [])
            
            # Create a mapping from Value (like G0, G1, etc.) to Name
            value_to_name = {}
            for item in select_items:
                if "Value" in item and "Name" in item:
                    col_name = item["Name"]
                    # Remove "Saker." prefix if present
                    if col_name.startswith("Saker."):
                        col_name = col_name[6:]  # Remove "Saker."
                    value_to_name[item["Value"]] = col_name
            
            # Get the schema from DM1 to understand actual column order
            if not dm_data or "S" not in dm_data[0]:
                print("WARNING: No schema found in DM1 data")
                return []
                
            schema = dm_data[0]["S"]
            columns = []
            
            # Map schema positions to actual column names
            for schema_item in schema:
                if "N" in schema_item:  # N is the reference like G0, G1, etc.
                    reference = schema_item["N"]
                    if reference in value_to_name:
                        columns.append(value_to_name[reference])
                    else:
                        columns.append(f"Unknown_{reference}")
                else:
                    columns.append(f"Column_{len(columns)}")
            
            return columns
        except Exception as e:
            print(f"WARNING: Failed to discover columns from schema: {e}")
            return []
    
    def discover_columns_from_descriptor(self, data: Dict) -> List[str]:
        """Dynamically discover column names from PowerBI descriptor (deprecated - kept for compatibility)"""
        try:
            descriptor = data["results"][0]["result"]["data"]["descriptor"]
            select_items = descriptor.get("Select", [])
            
            columns = []
            for item in select_items:
                # Try multiple ways to get column name
                col_name = None
                
                if "NativeReferenceName" in item:
                    col_name = item["NativeReferenceName"]
                elif "Name" in item:
                    col_name = item["Name"]
                elif "Column" in item and "Property" in item["Column"]:
                    col_name = item["Column"]["Property"]
                
                if col_name:
                    # Remove "Saker." prefix if present
                    if col_name.startswith("Saker."):
                        col_name = col_name[6:]  # Remove "Saker."
                    columns.append(col_name)
                else:
                    columns.append(f"Column_{len(columns)}")
            
            return columns
        except Exception as e:
            print(f"WARNING: Failed to discover columns from descriptor: {e}")
            return []
    
    def process_single_query(self, query_config: Dict[str, Any], raw_data_file: str) -> Optional[pd.DataFrame]:
        """Process a single query and return DataFrame"""
        query_name = query_config['name']
        print(f"Processing {query_name}...")
        
        try:
            # Load raw data
            with open(raw_data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Extract data structure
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
            
            # Find PH block that contains actual tabular data (prioritize DM1 over DM0)
            ph_with_data = None
            dm_data = None
            dm_key_found = None
            
            # First, specifically look for DM1 which typically contains the actual data rows
            for ph in ds0.get("PH", []):
                if "DM1" in ph and ph["DM1"]:
                    ph_with_data = ph
                    dm_data = ph["DM1"]
                    dm_key_found = "DM1"
                    print(f"DEBUG: Found DM1 with {len(ph['DM1'])} items")
                    break
            
            # If no DM1, fall back to DM0
            if not dm_data:
                for ph in ds0.get("PH", []):
                    if "DM0" in ph and ph["DM0"]:
                        ph_with_data = ph
                        dm_data = ph["DM0"]
                        dm_key_found = "DM0"
                        break
            
            if not dm_data:
                print(f"ERROR: No tabular data found in {query_name}")
                return None
            
            # Discover columns using the actual DM1 schema
            column_names = self.discover_columns_from_schema(data, dm_data)
            if not column_names:
                print(f"WARNING: No columns discovered for {query_name}")
                return None
            
            print(f"Discovered {len(column_names)} columns: {column_names[:5]}...")
            
            # Extract schema from first element
            schema = dm_data[0]["S"] if dm_data and "S" in dm_data[0] else []
            
            # All elements in dm_data are data rows
            rows = dm_data
            
            # Reconstruct data
            reconstructed_rows = self.reconstruct_arrays_correct(schema, rows, value_dicts)
            
            # Create DataFrame with dynamic columns
            records = []
            for row_idx, row_values in enumerate(reconstructed_rows):
                record = {}
                for col_idx, col_name in enumerate(column_names):
                    if col_idx < len(row_values):
                        decoded_val = self.decode_value(row_values[col_idx], col_idx, schema, value_dicts)
                        record[col_name] = decoded_val
                    else:
                        record[col_name] = ""
                
                # Add metadata columns
                record['Segment'] = query_config['segment']
                record['DataType'] = query_config['data_type']
                
                records.append(record)
            
            df = pd.DataFrame(records)
            print(f"Processed {len(df)} records for {query_name}")
            return df
            
        except Exception as e:
            print(f"ERROR: Failed to process {query_name}: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def save_individual_csv(self, df: pd.DataFrame, query_name: str) -> str:
        """Save individual query results to CSV"""
        csv_file = os.path.join(self.output_dir, f"{query_name}.csv")
        df.to_csv(csv_file, sep=';', index=False, encoding='utf-8')
        print(f"Saved {query_name}: {csv_file}")
        return csv_file
    
    def create_master_csv(self, all_dataframes: List[Tuple[str, pd.DataFrame]]) -> str:
        """Combine all DataFrames into master CSV"""
        print("Creating master CSV...")
        
        if not all_dataframes:
            print("ERROR: No data to combine")
            return ""
        
        # Combine all DataFrames
        combined_dfs = []
        for query_name, df in all_dataframes:
            if df is not None and not df.empty:
                combined_dfs.append(df)
                print(f"  Added {len(df)} records from {query_name}")
        
        if not combined_dfs:
            print("ERROR: No valid DataFrames to combine")
            return ""
        
        # Concatenate all DataFrames
        master_df = pd.concat(combined_dfs, ignore_index=True, sort=False)
        
        # Save master CSV
        master_csv = os.path.join(self.output_dir, "master_combined_data.csv")
        master_df.to_csv(master_csv, sep=';', index=False, encoding='utf-8')
        
        print(f"Master CSV created: {master_csv}")
        print(f"Total combined records: {len(master_df)}")
        
        # Summary by segment and data type
        summary = master_df.groupby(['Segment', 'DataType']).size().reset_index(name='Count')
        print("Summary by category:")
        for _, row in summary.iterrows():
            print(f"  {row['Segment']} - {row['DataType']}: {row['Count']} records")
        
        return master_csv
    
    def run(self, fetch_fresh: bool = False, update_curls: Optional[bool] = None, auto_update: bool = False, save_raw: bool = False) -> None:
        """Main execution for multiple queries with cURL update support"""
        print("=== MULTI-QUERY STATNETT POWERBI SCRAPER ===")
        
        # Check if cURL update is needed (before discovering queries)
        needs_update = update_curls or self.should_update_curls()
        if needs_update:
            if update_curls or auto_update or self.prompt_curl_update():
                if self.update_curl_files():
                    print("SUCCESS: cURL files updated successfully, continuing with data extraction...")
                else:
                    print("WARNING: cURL update failed, continuing with existing files...")
                    
        # Discover all queries
        queries = self.discover_queries()
        if not queries:
            print("ERROR: No query configurations found in data folder")
            print(f"TIP: Please add cURL files to: {self.data_dir}")
            print(f"TIP: You can generate them with: python extract_curls.py --all")
            return
        
        print(f"Found {len(queries)} query configurations:")
        for q in queries:
            print(f"  - {q['name']} ({q['segment']} - {q['data_type']})")
        
        # Process each query
        all_results = []
        
        for query_config in queries:
            try:
                # Fetch raw data
                raw_file = self.fetch_query_data(query_config, fetch_fresh, save_raw)
                if not raw_file:
                    continue
                
                # Process data
                df = self.process_single_query(query_config, raw_file)
                if df is not None and not df.empty:
                    # Save individual CSV
                    self.save_individual_csv(df, query_config['name'])
                    all_results.append((query_config['name'], df))
                
                # Clean up raw file if not saving raw responses
                if not save_raw and raw_file and os.path.exists(raw_file):
                    try:
                        os.remove(raw_file)
                    except Exception:
                        pass  # Ignore cleanup errors
                
            except Exception as e:
                print(f"ERROR: Error processing {query_config['name']}: {e}")
        
        # Create master CSV
        if all_results:
            master_file = self.create_master_csv(all_results)
            
            print(f"\n=== PROCESSING COMPLETE ===")
            print(f"Output directory: {self.output_dir}")
            print(f"Individual CSVs: {len(all_results)}")
            print(f"Master CSV: {master_file}")
            if save_raw:
                print(f"Raw JSON files: {len(queries)} (preserved for debugging)")
            else:
                print(f"Raw JSON files: cleaned up (use --save-raw to preserve)")
        else:
            print("ERROR: No data was successfully processed")
            if self.extraction_errors:
                print(f"\nWARNING: {len(self.extraction_errors)} extraction errors detected")
                print("TIP: Consider updating cURL files with: python main.py --update-curls")

def main():
    """Entry point with enhanced command line options"""
    parser = argparse.ArgumentParser(description='Multi-Query Statnett PowerBI Data Scraper with cURL auto-update')
    parser.add_argument('--fresh', '-f', action='store_true', help='Fetch fresh data from API')
    parser.add_argument('--workspace', default='c:\\Workspace\\DataScraper', help='Workspace directory')
    parser.add_argument('--update-curls', action='store_true', help='Force update cURL files before processing')
    parser.add_argument('--auto-update', action='store_true', help='Automatically update cURL files when needed (no prompts)')
    parser.add_argument('--save-raw', action='store_true', help='Save raw JSON responses for debugging')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("MULTI-QUERY POWERBI PARSER")
    print("=" * 60)
    
    scraper = MultiQueryPowerBIParser(workspace_dir=args.workspace)
    
    import time
    start_time = time.time()
    
    if args.fresh:
        print("Fresh data mode - fetching from API...")
    else:
        print("Cache mode - using existing data where available...")
        
    if args.update_curls:
        print("Force updating cURL files...")
        
    if args.auto_update:
        print("Auto-update mode enabled...")
    
    scraper.run(
        fetch_fresh=args.fresh, 
        update_curls=args.update_curls,
        auto_update=args.auto_update,
        save_raw=args.save_raw
    )
    
    elapsed = time.time() - start_time
    print(f"\n Total execution time: {elapsed:.2f} seconds")
    
    print("\nUsage examples:")
    print("  python main.py                          # Use cached data")
    print("  python main.py --fresh                  # Fetch fresh data")
    print("  python main.py --fresh --save-raw       # Fetch fresh data and keep raw JSON")
    print("  python main.py --update-curls           # Force update cURL files first")
    print("  python main.py --fresh --auto-update    # Fresh data with auto cURL updates")
    print("  python main.py --workspace /path        # Custom workspace")

if __name__ == "__main__":
    main()