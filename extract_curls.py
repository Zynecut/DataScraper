import json
import time
import re
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional
from pathlib import Path

from playwright.sync_api import sync_playwright, Page, Browser
import asyncio

class PowerBICurlExtractor:
    """Extract cURL commands from PowerBI dashboard"""
    
    def __init__(self, workspace_dir: str = "c:\\Workspace\\DataScraper", mode: str = "reservations"):
        self.workspace_dir = workspace_dir
        self.data_dir = Path(workspace_dir) / "data"
        self.data_dir.mkdir(exist_ok=True)
        self.mode = mode
        
        # Configure URLs and buttons based on mode
        if mode == "reservations":
            self.powerbi_url = "https://app.powerbi.com/view?r=eyJrIjoiZTVkMmNiNDQtM2VhZi00OGQ0LWE0YTAtMjMyOGMxMzhlYmZmIiwidCI6ImE4ZDYxNDYyLWYyNTItNDRiMi1iZjZhLWQ3MjMxOTYwYzA0MSIsImMiOjh9&pageName=ccba661604c0f2acf1b4"
            self.target_button_text = "Se liste over reservasjoner"
            self.initial_query_count = 6
            self.expected_new_queries = 2
        elif mode == "queue":
            self.powerbi_url = "https://app.powerbi.com/view?r=eyJrIjoiYTM4N2MzZGMtMGMwYi00MjMwLThjNWYtYTBhMmNkYTVkNmFmIiwidCI6ImE4ZDYxNDYyLWYyNTItNDRiMi1iZjZhLWQ3MjMxOTYwYzA0MSIsImMiOjh9&pageName=e919fd623fe16c1f1b5b"
            self.target_button_text = "Se liste over saker i kapasitetskø"
            self.initial_query_count = 7
            self.expected_new_queries = 2
        else:
            raise ValueError(f"Unknown mode: {mode}. Use 'reservations' or 'queue'")
            
        self.captured_requests = []
    
    def setup_request_capture(self, page: Page) -> None:
        """Setup network request capture"""
        def capture_request(request):
            if "querydata" in request.url and request.method == "POST":
                try:
                    self.captured_requests.append({
                        'url': request.url,
                        'headers': request.headers,
                        'payload': request.post_data,
                        'timestamp': time.time()
                    })
                    print(f"Captured request to: {request.url[:100]}...")
                except Exception as e:
                    print(f"WARNING: Error capturing request: {e}")
        
        page.on("request", capture_request)

    def find_and_click_button_enhanced(self, page: Page) -> bool:
        """Enhanced button finding with Playwright's superior iframe handling"""
        print(f"Looking for button: '{self.target_button_text}'")
        
        # Strategy 1: Direct search in main frame
        print("[INFO] Strategy 1: Direct search in main frame...")
        try:
            # Wait for page to be fully loaded
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(5000)  # 5 second wait for PowerBI elements
            
            # Try to find button with text content
            button = page.get_by_text(self.target_button_text).first
            if button.is_visible():
                button.scroll_into_view_if_needed()
                button.click()
                print("[SUCCESS] Button clicked in main frame!")
                return True
        except Exception as e:
            print(f"[INFO] Button not found in main frame: {e}")
        
        # Strategy 2: Search in all frames (Playwright handles this better)
        print("[INFO] Strategy 2: Searching in all frames...")
        try:
            # Get all frames
            frames = page.frames
            print(f"[INFO] Found {len(frames)} frames to check")
            
            for i, frame in enumerate(frames):
                try:
                    print(f"[INFO] Checking frame {i+1}/{len(frames)}...")
                    
                    # Multiple selector strategies
                    selectors = [
                        f'text="{self.target_button_text}"',
                        f'text=*"{self.target_button_text}"*',
                        'text="Se liste over reservasjoner"',
                        'text=*"Se liste"*',
                        'text=*"reservasjoner"*',
                        '[role="button"]:has-text("Se liste")',
                        'div:has-text("Se liste over reservasjoner")',
                        'span:has-text("Se liste over reservasjoner")'
                    ]
                    
                    for j, selector in enumerate(selectors):
                        try:
                            elements = frame.locator(selector)
                            count = elements.count()
                            print(f"[DEBUG] Selector {j+1} found {count} elements")
                            
                            if count > 0:
                                for k in range(count):
                                    element = elements.nth(k)
                                    if element.is_visible():
                                        text = element.text_content()
                                        print(f"[DEBUG] Found visible element: {text[:50]}")
                                        
                                        if self.target_button_text.lower() in text.lower():
                                            print(f"[SUCCESS] Target button found in frame {i+1}!")
                                            
                                            # Multiple click strategies
                                            click_success = False
                                            
                                            # Method 1: Regular click
                                            try:
                                                element.scroll_into_view_if_needed()
                                                element.click()
                                                click_success = True
                                                print("[SUCCESS] Regular click worked!")
                                            except Exception:
                                                pass
                                            
                                            # Method 2: Force click
                                            if not click_success:
                                                try:
                                                    element.click(force=True)
                                                    click_success = True
                                                    print("[SUCCESS] Force click worked!")
                                                except Exception:
                                                    pass
                                            
                                            # Method 3: JavaScript click
                                            if not click_success:
                                                try:
                                                    element.evaluate("el => el.click()")
                                                    click_success = True
                                                    print("[SUCCESS] JavaScript click worked!")
                                                except Exception:
                                                    pass
                                            
                                            if click_success:
                                                return True
                                            
                        except Exception as e:
                            continue
                            
                except Exception as e:
                    print(f"[WARN] Error in frame {i+1}: {e}")
                    continue
                    
        except Exception as e:
            print(f"[WARN] Error in frame search: {e}")
        
        # Strategy 3: JavaScript-based global search with Playwright
        print("[INFO] Strategy 3: JavaScript global search...")
        try:
            script = f"""
            () => {{
                function findAndClickButton() {{
                    // Search in main document
                    const walker = document.createTreeWalker(
                        document.body,
                        NodeFilter.SHOW_TEXT,
                        null,
                        false
                    );
                    
                    let textNode;
                    while (textNode = walker.nextNode()) {{
                        if (textNode.textContent.includes('{self.target_button_text}')) {{
                            const element = textNode.parentElement;
                            element.scrollIntoView();
                            element.click();
                            return 'clicked_main';
                        }}
                    }}
                    
                    // Search in all iframes
                    const iframes = document.querySelectorAll('iframe');
                    for (let i = 0; i < iframes.length; i++) {{
                        try {{
                            const iframeDoc = iframes[i].contentDocument || iframes[i].contentWindow.document;
                            const iframeWalker = iframeDoc.createTreeWalker(
                                iframeDoc.body,
                                NodeFilter.SHOW_TEXT,
                                null,
                                false
                            );
                            
                            let iframeTextNode;
                            while (iframeTextNode = iframeWalker.nextNode()) {{
                                if (iframeTextNode.textContent.includes('{self.target_button_text}')) {{
                                    const element = iframeTextNode.parentElement;
                                    element.scrollIntoView();
                                    element.click();
                                    return 'clicked_iframe_' + i;
                                }}
                            }}
                        }} catch (e) {{
                            continue;
                        }}
                    }}
                    return 'not_found';
                }}
                return findAndClickButton();
            }}
            """
            result = page.evaluate(script)
            if result and result.startswith('clicked'):
                print(f"[SUCCESS] JavaScript click: {result}")
                return True
                
        except Exception as e:
            print(f"[WARN] JavaScript click failed: {e}")
        
        print(f"[ERROR] Could not find or click button '{self.target_button_text}'")
        return False
    
    def wait_for_queries_and_capture(self, page: Page) -> List[Dict[str, Any]]:
        """Wait for PowerBI queries to be generated and capture network requests"""
        print("Waiting for PowerBI queries to be generated...")
        
        # Initial wait for queries to start after button click
        time.sleep(5)  # Wait for button action to trigger queries
        
        # Try scrolling and interacting to trigger more queries
        try:
            print("Scrolling page to trigger additional queries...")
            page.mouse.wheel(0, 500)
            time.sleep(3)
            page.mouse.wheel(0, -500)
            time.sleep(3)
        except Exception as e:
            print(f"WARNING: Scrolling failed: {e}")
        
        # Monitor for query completion with longer timeout
        max_wait = 60  # Increased timeout
        start_time = time.time()
        last_query_count = 0
        stable_count = 0
        
        while time.time() - start_time < max_wait:
            query_count = len(self.captured_requests)
            
            if query_count > last_query_count:
                print(f"Found {query_count} queries so far...")
                last_query_count = query_count
                stable_count = 0
            else:
                stable_count += 1
            
            # Wait longer for more queries, especially detailed ones
            if query_count >= 4 and stable_count >= 10:  # Wait 10 seconds of stability
                print(f"Query generation appears complete ({query_count} total queries)")
                break
            
            time.sleep(1)
        
        # Final wait to ensure all requests are captured
        time.sleep(10)  # Longer final wait
        
        print(f"Total captured {len(self.captured_requests)} querydata requests")
        return self.captured_requests.copy()
    
    def wait_for_new_queries_after_click(self, page: Page, initial_count: int) -> List[Dict[str, Any]]:
        """Wait for new queries to appear after button click (expecting detailed table queries)"""
        print(f"Waiting for detailed table queries after button click ({self.mode} mode)...")
        print(f"Expected: {initial_count} -> {initial_count + self.expected_new_queries} queries")
        
        # Wait longer for the table to load and generate detailed queries
        max_wait = 60  # Very long wait time for detailed queries
        start_time = time.time()
        detailed_queries_found = 0
        
        while time.time() - start_time < max_wait:
            current_count = len(self.captured_requests)
            new_count = current_count - initial_count
            
            # Check for detailed queries (with multiple projections)
            detailed_queries_found = 0
            for req in self.captured_requests[initial_count:]:
                try:
                    payload = json.loads(req['payload']) if isinstance(req['payload'], str) else req['payload']
                    payload_str = json.dumps(payload)
                    
                    # Look for detailed queries with multiple projections/columns
                    projections_match = re.search(r'"Projections":\[([^\]]+)\]', payload_str)
                    select_count = payload_str.count('"Select"')
                    
                    if projections_match:
                        projection_items = projections_match.group(1).split(',')
                        if len(projection_items) > 3:  # Detailed queries have many projections
                            detailed_queries_found += 1
                    elif select_count > 5:  # Alternative check for detailed queries
                        detailed_queries_found += 1
                        
                except Exception:
                    continue
            
            print(f"Current: {current_count} total, {new_count} new, {detailed_queries_found} detailed queries")
            
            # We need at least the expected number of detailed queries
            if detailed_queries_found >= self.expected_new_queries:
                print(f"Found {detailed_queries_found} detailed queries!")
                break
            
            # Also wait for some minimum number of new queries based on mode
            min_queries = 6 if self.mode == "reservations" else 8  # Queue mode expects more queries
            if new_count >= min_queries:
                print(f"Found {new_count} new queries, checking for detailed data...")
                time.sleep(5)  # Give a bit more time for detailed queries
                break
                
            time.sleep(3)  # Increased polling interval
        
        # Return only the NEW queries (the ones added after button click)
        new_queries = self.captured_requests[initial_count:]
        print(f"Returning {len(new_queries)} new queries for processing")
        
        return new_queries
    
    def filter_latest_reserved_queries(self, query_requests: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filter to get only the latest 2 queries related to reservations with detailed data"""
        print("Filtering for latest reservation queries...")
        
        # Sort by timestamp to get newest first
        sorted_requests = sorted(query_requests, key=lambda x: x.get('timestamp', 0), reverse=True)
        
        # Look for reservation-related queries with detailed data
        reserved_queries = []
        for req in sorted_requests:
            try:
                payload = json.loads(req['payload']) if isinstance(req['payload'], str) else req['payload']
                payload_str = json.dumps(payload).lower()
                
                # Check if this looks like a relevant query based on mode
                mode_keywords = {
                    'reservations': ['reserv', 'forbruk', 'produksjon'],
                    'queue': ['kø', 'queue', 'saker', 'forbruk', 'produksjon']
                }
                if any(keyword in payload_str for keyword in mode_keywords[self.mode]):
                    # Count the number of Select fields and projections to prefer detailed queries
                    select_count = payload_str.count('"select"')
                    
                    # Look for projections in different case variations
                    projections_match = re.search(r'"[Pp]rojections":\[([^\]]+)\]', payload_str)
                    projection_count = 0
                    if projections_match:
                        projection_items = projections_match.group(1).split(',')
                        projection_count = len([item for item in projection_items if item.strip()])
                    
                    # More comprehensive check for detailed data
                    # Detailed queries typically have many Select fields or many projections
                    has_many_selects = select_count > 5
                    has_many_projections = projection_count > 3
                    has_table_indicators = any(indicator in payload_str for indicator in [
                        '"datavolume":4',  # Table view data volume
                        '"primary":{"window"',  # Windowed data
                        '"groupings":[{',  # Multiple groupings
                        'DM1',  # Detailed model indicator
                    ])
                    
                    is_detailed = has_many_selects or has_many_projections or has_table_indicators
                    
                    query_info = {
                        'request': req,
                        'projection_count': projection_count,
                        'is_detailed': is_detailed,
                        'timestamp': req.get('timestamp', 0)
                    }
                    reserved_queries.append(query_info)
                    
                    detail_type = "detailed" if is_detailed else "summary"
                    print(f"Found reservation query ({detail_type}, {projection_count} projections, timestamp: {req.get('timestamp', 0)})")
                    
            except Exception as e:
                print(f"WARNING: Error analyzing query: {e}")
                continue
        
        # Prioritize detailed queries first, then by timestamp
        reserved_queries.sort(key=lambda x: (-int(x['is_detailed']), -x['projection_count'], -x['timestamp']))
        
        # Extract just the requests from detailed queries, limit to 2
        detailed_queries = [q['request'] for q in reserved_queries if q['is_detailed']]
        if len(detailed_queries) >= 2:
            latest_two = detailed_queries[:2]
        else:
            # Fallback to any reservation queries if not enough detailed ones
            latest_two = [q['request'] for q in reserved_queries[:2]]
        
        print(f"Selected {len(latest_two)} reservation queries (prioritizing detailed data)")
        
        return latest_two
    
    def convert_to_curl_bash(self, query_request: Dict[str, Any], filename: str) -> str:
        """Convert network request to Windows-compatible cURL format"""
        url = query_request['url']
        headers = query_request['headers']
        payload = query_request['payload']
        
        # Build cURL command for Windows
        curl_lines = [
            "# PowerBI Query cURL - Auto-extracted for Windows",
            f"# Extracted on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "curl -X POST ^",
            f'  "{url}" ^'
        ]
        
        # Add headers
        for key, value in headers.items():
            # Skip headers that might cause issues or are auto-generated
            if key.lower() in ['content-length', 'host', 'connection']:
                continue
            curl_lines.append(f'  -H "{key}: {value}" ^')
        
        # Add payload - no escaping needed, just save the raw JSON
        if isinstance(payload, str):
            curl_lines.append(f'  --data-raw {payload}')
        else:
            # Convert to JSON string
            payload_str = json.dumps(payload, separators=(',', ':'))
            curl_lines.append(f'  --data-raw {payload_str}')
        
        return '\n'.join(curl_lines)
    
    def save_curl_files(self, query_requests: List[Dict[str, Any]]) -> List[str]:
        """Save cURL commands to files"""
        saved_files = []
        
        # Create backup of existing files
        backup_dir = self.data_dir / f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        backup_dir.mkdir(exist_ok=True)
        
        # Backup existing cURL files
        for existing_file in self.data_dir.glob("bash_cURL_*.txt"):
            backup_file = backup_dir / existing_file.name
            backup_file.write_text(existing_file.read_text(encoding='utf-8'), encoding='utf-8')
            print(f"Backed up {existing_file.name} to {backup_dir}")
        
        # Save new cURL files
        for i, req in enumerate(query_requests, 1):
            try:
                # Determine query type from payload
                payload_str = req['payload'] if isinstance(req['payload'], str) else json.dumps(req['payload'])
                
                # Look for the key indicators in the payload
                # The PowerBI filter condition contains: "Forbruk / produksjon" with values "Produksjon" or "Forbruk"
                is_produksjon = False
                is_forbruk = False
                is_reservert = False
                is_queue = False
                
                # Check for produksjon/forbruk in filter conditions
                if '"Forbruk / produksjon"' in payload_str:
                    if '"Value":"\'Produksjon\'"' in payload_str or '"Value":"\\"Produksjon\\""' in payload_str:
                        is_produksjon = True
                        print(f"[DEBUG] Query {i}: Detected Produksjon from filter condition")
                    elif '"Value":"\'Forbruk\'"' in payload_str or '"Value":"\\"Forbruk\\""' in payload_str:
                        is_forbruk = True
                        print(f"[DEBUG] Query {i}: Detected Forbruk from filter condition")
                
                # Check for reservert vs queue indicators
                if 'Reservert kapasitet' in payload_str:
                    is_reservert = True
                elif 'Kapasitet i kø' in payload_str or 'Kapasitet i k' in payload_str:
                    is_queue = True
                
                # Generate filename based on detected type and mode
                if self.mode == "reservations":
                    if is_reservert:
                        if is_produksjon:
                            filename = "bash_cURL_reservert_produksjon.txt"
                        elif is_forbruk:
                            filename = "bash_cURL_reservert_forbruk.txt"
                        else:
                            # Fallback based on position
                            if i == 1:
                                filename = "bash_cURL_reservert_produksjon.txt"
                                print(f"[DEBUG] Query {i}: Using position fallback - Produksjon")
                            else:
                                filename = "bash_cURL_reservert_forbruk.txt" 
                                print(f"[DEBUG] Query {i}: Using position fallback - Forbruk")
                    else:
                        filename = f"bash_cURL_reservert_query_{i}.txt"
                elif self.mode == "queue":
                    if is_queue:
                        if is_produksjon:
                            filename = "bash_cURL_queue_produksjon.txt"
                        elif is_forbruk:
                            filename = "bash_cURL_queue_forbruk.txt"
                        else:
                            # Fallback based on position
                            if i == 1:
                                filename = "bash_cURL_queue_produksjon.txt"
                                print(f"[DEBUG] Query {i}: Using position fallback - Produksjon")
                            else:
                                filename = "bash_cURL_queue_forbruk.txt"
                                print(f"[DEBUG] Query {i}: Using position fallback - Forbruk")
                    else:
                        filename = f"bash_cURL_queue_query_{i}.txt"
                else:
                    # Ultimate fallback
                    filename = f"bash_cURL_{self.mode}_query_{i}.txt"
                    print(f"[DEBUG] Query {i}: Using generic fallback filename")
                
                curl_content = self.convert_to_curl_bash(req, filename)
                
                filepath = self.data_dir / filename
                filepath.write_text(curl_content, encoding='utf-8')
                
                print(f"Saved cURL: {filepath}")
                saved_files.append(str(filepath))
                
            except Exception as e:
                print(f"ERROR: Error saving query {i}: {e}")
        
        return saved_files
    
    def extract_curls(self, headless: bool = False) -> bool:
        """Main extraction process"""
        
        with sync_playwright() as p:
            browser = None
            try:
                # Launch browser
                browser = p.chromium.launch(
                    headless=headless,
                    args=[
                        "--disable-web-security",
                        "--disable-features=VizDisplayCompositor",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                    ]
                )
                
                # Create context with stealth settings
                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    viewport={'width': 1920, 'height': 1080},
                    java_script_enabled=True
                )
                
                page = context.new_page()
                
                # Setup request capture
                self.setup_request_capture(page)
                
                # Navigate to PowerBI
                print("Loading PowerBI dashboard...")
                page.goto(self.powerbi_url, wait_until="networkidle")
                
                # Wait for initial load
                print("Waiting for PowerBI to load...")
                time.sleep(5)  # Reduced initial wait as requested
                
                # Count initial queries (should be 6)
                initial_query_count = len(self.captured_requests)
                print(f"Initial query count: {initial_query_count}")
                
                # Store initial queries
                initial_requests = self.captured_requests.copy()
                
                # Find and click the button
                print(f"Looking for button '{self.target_button_text}'...")
                button_clicked = self.find_and_click_button_enhanced(page)
                
                if not button_clicked:
                    print("ERROR: Failed to click button - trying to continue anyway...")
                    if not headless:
                        input("Please manually click the button, then press Enter to continue...")
                else:
                    print("Button clicked successfully!")
                    print("Waiting for reservation table to fully load...")
                    time.sleep(15)  # Longer wait for table data to load
                    
                    # Try multiple interactions to trigger detailed table queries
                    try:
                        print("Interacting with page to trigger detailed data loading...")
                        
                        # Scroll to see more data and trigger pagination/windowing
                        print("Scrolling to trigger data loading...")
                        for i in range(3):
                            page.mouse.wheel(0, 500)
                            time.sleep(2)
                            page.mouse.wheel(0, -500) 
                            time.sleep(2)
                        
                        # Try clicking in different areas to ensure focus
                        print("Clicking to ensure table focus...")
                        page.mouse.click(960, 600)  # Click center of screen
                        time.sleep(3)
                        
                        # Try keyboard interactions
                        print("Pressing keys to trigger table interactions...")
                        page.keyboard.press('Tab')
                        time.sleep(1)
                        page.keyboard.press('ArrowDown')
                        time.sleep(2)
                        page.keyboard.press('ArrowUp')
                        time.sleep(3)
                        
                    except Exception as e:
                        print(f"WARNING: Page interactions failed: {e}")
                    
                    # Final long wait for detailed queries to be generated
                    print("Final wait for detailed table queries...")
                    time.sleep(20)  # Long final wait
                
                # Wait for NEW queries to be generated after button click
                query_requests = self.wait_for_new_queries_after_click(page, initial_query_count)
                
                if not query_requests:
                    print("ERROR: No querydata requests captured")
                    return False
                
                # Filter for the latest reservation queries
                latest_queries = self.filter_latest_reserved_queries(query_requests)
                
                if not latest_queries:
                    print("ERROR: No reservation queries found")
                    return False
                
                # Save cURL files
                saved_files = self.save_curl_files(latest_queries)
                
                print(f"\nSUCCESS! Extracted {len(saved_files)} cURL files:")
                for file in saved_files:
                    print(f"   - {file}")
                
                return True
                
            except Exception as e:
                print(f"ERROR: Extraction failed: {e}")
                import traceback
                traceback.print_exc()
                return False
                
            finally:
                if not headless:
                    input("Press Enter to close browser...")
                if browser:
                    try:
                        browser.close()
                    except:
                        pass

def main():
    """CLI interface for cURL extraction"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Extract PowerBI cURL commands')
    parser.add_argument('--headless', action='store_true', help='Run in headless mode')
    parser.add_argument('--workspace', default='c:\\Workspace\\DataScraper', help='Workspace directory')
    parser.add_argument('--mode', choices=['reservations', 'queue', 'both'], default='reservations', 
                        help='Extraction mode: reservations (default), queue, or both')
    parser.add_argument('--all', action='store_true', 
                        help='Extract both reservations and queue (same as --mode both)')
    
    args = parser.parse_args()
    
    # Handle --all flag or --mode both
    if args.all or args.mode == 'both':
        modes_to_run = ['reservations', 'queue']
        print("=" * 60)
        print("POWERBI CURL EXTRACTOR - BOTH MODES")
        print("=" * 60)
    else:
        modes_to_run = [args.mode]
        print("=" * 60)
        print(f"POWERBI CURL EXTRACTOR - {args.mode.upper()} MODE")
        print("=" * 60)
    
    total_success = True
    results = []
    
    for mode in modes_to_run:
        print(f"\n{'='*20} {mode.upper()} EXTRACTION {'='*20}")
        
        extractor = PowerBICurlExtractor(workspace_dir=args.workspace, mode=mode)
        
        print(f"Starting PowerBI cURL extraction...")
        print(f"Target URL: {extractor.powerbi_url[:120]}...")
        print(f"Target button: '{extractor.target_button_text}'")
        
        success = extractor.extract_curls(headless=args.headless)
        results.append((mode, success))
        
        if success:
            print(f"\n{mode.capitalize()} extraction completed successfully!")
        else:
            print(f"\n{mode.capitalize()} extraction failed!")
            total_success = False
        
        # Add a pause between extractions if running both
        if len(modes_to_run) > 1 and mode != modes_to_run[-1]:
            print("\nPausing 5 seconds between extractions...")
            time.sleep(5)
    
    # Final summary
    print(f"\n{'='*60}")
    print("EXTRACTION SUMMARY")
    print(f"{'='*60}")
    
    for mode, success in results:
        status = "SUCCESS" if success else "FAILED"
        print(f"  {mode.capitalize():12} : {status}")
    
    if total_success:
        print(f"\nAll extractions completed successfully!")
        print("You can now run: python main.py --fresh")
    else:
        print(f"\nWARNING: Some extractions failed")
        print("Try running with --headless false to debug interactively")

if __name__ == "__main__":
    main()
    
"""
Usage Examples:

1. Extract reservation cURLs (default mode):
   python extract_curls.py
   python extract_curls.py --mode reservations

2. Extract queue cURLs:
   python extract_curls.py --mode queue

3. Extract BOTH reservation AND queue cURLs (recommended):
   python extract_curls.py --mode both
   python extract_curls.py --all

4. Run with manual debugging (non-headless):
   python extract_curls.py --mode both

5. Custom workspace:
   python extract_curls.py --all --workspace "C:\\MyWorkspace"

The script will:
- Navigate to the appropriate PowerBI dashboard(s)
- Find and click the target button(s)  
- Capture network requests for detailed data queries
- Save Windows-compatible cURL files to data/ directory
- Create backups of existing files
- Run both modes sequentially when using --all or --mode both
"""