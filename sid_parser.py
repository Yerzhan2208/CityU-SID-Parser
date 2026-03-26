from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import time
import pandas as pd
import re
from typing import List, Dict, Optional

class CityUStudentParser:
    def __init__(self, headless: bool = False):
        """
        Initialize the Selenium webdriver with options
        """
        self.options = Options()
        if headless:
            self.options.add_argument('--headless')
        
        # Essential options for stability
        self.options.add_argument('--no-sandbox')
        self.options.add_argument('--disable-dev-shm-usage')
        self.options.add_argument('--disable-gpu')
        self.options.add_argument('--window-size=1920,1080')
        self.options.add_argument('--disable-blink-features=AutomationControlled')
        
        self.driver = None
        self.wait = None
        
    def start_driver(self):
        """Start the Chrome webdriver"""
        try:
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=self.options)
            self.wait = WebDriverWait(self.driver, 10)
            print("WebDriver started successfully")
            return True
        except Exception as e:
            print(f"Error starting WebDriver: {e}")
            return False
    
    def close_driver(self):
        """Close the webdriver"""
        if self.driver:
            self.driver.quit()
            print("WebDriver closed")
    
    def wait_for_manual_login(self, target_url: str = "https://banweb.cityu.edu.hk/pls/PROD/hwskfste_cityu.P_Enquiry"):
        """
        Wait for user to manually log in and navigate to the search page
        
        Args:
            target_url: The URL of the search page to wait for
        """
        print("\n" + "="*60)
        print("MANUAL LOGIN REQUIRED")
        print("="*60)
        print("1. A browser window will open")
        print("2. Please log in manually to the CityU portal")
        print(f"3. Navigate to the search page: {target_url}")
        print("4. Once you're on the search page, return here and press Enter")
        print("5. The script will then automatically perform the searches")
        print("="*60)
        
        input("\nPress Enter after you've logged in and are on the search page...")
        
        # Verify we're on the correct page
        current_url = self.driver.current_url
        print(f"\nCurrent URL: {current_url}")
        
        if "Enquiry" in current_url or "hwskfste" in current_url:
            print("Successfully detected search page. Proceeding with searches...")
            return True
        else:
            print("Warning: Current URL doesn't look like the search page.")
            proceed = input("Do you want to continue anyway? (y/n): ").lower()
            return proceed == 'y'
    
    def search_student(self, student_id: str) -> bool:
        """
        Search for a student using the provided ID on the current page
        """
        try:
            print(f"\n--- Searching for Student ID: {student_id} ---")
            
            # Fill search form fields
            fields = {
                "STUD_ID": student_id,
            }
            
            # Fill each field
            fields_filled = 0
            for field_name, value in fields.items():
                try:
                    # Try by name first
                    element = self.driver.find_element(By.NAME, field_name)
                    element.clear()
                    element.send_keys(str(value))
                    print(f"  ✓ Filled {field_name}: {value}")
                    fields_filled += 1
                except:
                    try:
                        # Try by ID (common alternative)
                        element = self.driver.find_element(By.ID, field_name.lower())
                        element.clear()
                        element.send_keys(str(value))
                        print(f"  ✓ Filled {field_name} (by ID): {value}")
                        fields_filled += 1
                    except:
                        print(f"  ✗ Could not find field: {field_name}")
            
            if fields_filled == 0:
                print("  No form fields found. Are you on the correct page?")
                return False
            
            # Find and click submit button
            submit_selectors = [
                "input[value*='OK']",
                "input[value*='Submit']",
                "input[type='submit']"
            ]
            
            submit_button = None
            for selector in submit_selectors:
                try:
                    submit_button = self.driver.find_element(By.CSS_SELECTOR, selector)
                    if submit_button and submit_button.is_enabled():
                        print(f"  ✓ Found submit button with selector: {selector}")
                        break
                except:
                    continue
            
            if submit_button:
                # Scroll to button and click
                self.driver.execute_script("arguments[0].scrollIntoView(true);", submit_button)
                time.sleep(1)
                submit_button.click()
                print(f"  ✓ Search submitted for student ID: {student_id}")
                
                # Wait for results to load
                time.sleep(3)
                return True
            else:
                print("  ✗ Submit button not found")
                # Try JavaScript form submission as fallback
                try:
                    self.driver.execute_script("document.forms[0].submit();")
                    print("  ✓ Form submitted via JavaScript")
                    time.sleep(3)
                    return True
                except:
                    return False
                
        except Exception as e:
            print(f"  ✗ Error during search: {e}")
            return False
    
    def parse_student_info(self) -> Optional[Dict]:
        """
        Parse student information from the current page
        Extracts: Full Name, Student ID, Email
        """
        try:
            student_info = {}
            
            # Get the main content div
            body_div = self.driver.find_element(By.CLASS_NAME, "body")
            
            # Extract from h3 tag: "Student Status Information for: GAO Jing  (59364324)"
            try:
                h3_element = body_div.find_element(By.TAG_NAME, "h3")
                h3_text = h3_element.text
                print(f"  Found h3 text: {h3_text}")
                
                # Parse name and ID using regex
                # Pattern: "Student Status Information for: NAME (ID)"
                match = re.search(r'for:\s*([^(]+)\s*\((\d+)\)', h3_text)
                if match:
                    student_info['Full Name'] = match.group(1).strip()
                    student_info['Student ID'] = match.group(2).strip()
                    print(f"  ✓ Extracted Name: {student_info['Full Name']}")
                    print(f"  ✓ Extracted ID: {student_info['Student ID']}")
                else:
                    # Alternative parsing
                    parts = h3_text.split('for:')
                    if len(parts) > 1:
                        name_id_part = parts[1].strip()
                        # Extract ID in parentheses
                        id_match = re.search(r'\((\d+)\)', name_id_part)
                        if id_match:
                            student_info['Student ID'] = id_match.group(1)
                            # Extract name (everything before the ID parentheses)
                            name_part = name_id_part.split('(')[0].strip()
                            student_info['Full Name'] = name_part
                            print(f"  ✓ Extracted Name: {student_info['Full Name']}")
                            print(f"  ✓ Extracted ID: {student_info['Student ID']}")
            
            except Exception as e:
                print(f"  Could not extract from h3: {e}")
                student_info['Full Name'] = ''
                student_info['Student ID'] = ''
            
            # Extract email from the page
            try:
                # Look for the email row in tables
                tables = body_div.find_elements(By.TAG_NAME, "table")
                for table in tables:
                    rows = table.find_elements(By.TAG_NAME, "tr")
                    for row in rows:
                        row_text = row.text
                        if 'Email :' in row_text or 'Email:' in row_text:
                            # Extract email using regex
                            email_match = re.search(r'Email\s*:\s*([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', row_text)
                            if email_match:
                                student_info['Email'] = email_match.group(1)
                                print(f"  ✓ Extracted Email: {student_info['Email']}")
                                break
                            else:
                                # Alternative: get from the second column
                                cells = row.find_elements(By.TAG_NAME, "td")
                                if len(cells) >= 2:
                                    email_text = cells[1].text.strip()
                                    if '@' in email_text:
                                        student_info['Email'] = email_text
                                        print(f"  ✓ Extracted Email: {student_info['Email']}")
                                        break
                
                # If email not found in tables, try to find by direct text
                if 'Email' not in student_info:
                    page_text = self.driver.find_element(By.TAG_NAME, "body").text
                    email_match = re.search(r'Email\s*:\s*([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', page_text)
                    if email_match:
                        student_info['Email'] = email_match.group(1)
                        print(f"  ✓ Extracted Email from page text: {student_info['Email']}")
            
            except Exception as e:
                print(f"  Could not extract email: {e}")
                student_info['Email'] = ''
            
            return student_info
            
        except Exception as e:
            print(f"  Error parsing student info: {e}")
            return None
    
    def search_multiple_students(self, student_ids: List[str]) -> List[Dict]:
        """
        Search for multiple students and parse their information
        
        Args:
            student_ids: List of student IDs to search for
            
        Returns:
            List of dictionaries with student information
        """
        results = []
        
        for i, student_id in enumerate(student_ids):
            print(f"\n[{i+1}/{len(student_ids)}] Processing student ID: {student_id}")
            
            if self.search_student(student_id):
                student_data = self.parse_student_info()
                if student_data and any(student_data.values()):
                    results.append(student_data)
                    print(f"  ✓ Successfully retrieved data for {student_data.get('Full Name', 'Unknown')}")
                else:
                    print(f"  No data found for {student_id}")
                    results.append({
                        'Full Name': '',
                        'Student ID': student_id,
                        'Email': ''
                    })
            else:
                print(f"  ✗ Search failed for {student_id}")
                results.append({
                    'Full Name': '',
                    'Student ID': student_id,
                    'Email': ''
                })
            
            # Don't wait after the last search
            if i < len(student_ids) - 1:
                wait_time = 2
                print(f"  Waiting {wait_time} seconds before next search...")
                time.sleep(wait_time)
                try:
                    back_button = self.driver.find_element(By.CSS_SELECTOR, "input[value*='Back to ID search']")
                    back_button.click()
                    time.sleep(1)
                except:
                    print("  Could not find back button, navigating back manually")
                    self.driver.back()
                    time.sleep(1)
        
        return results
    
    def save_to_excel(self, results: List[Dict], filename: str = "student_results.xlsx"):
        """Save results to Excel file"""
        if results:
            df = pd.DataFrame(results)
            # Ensure columns are in the correct order
            column_order = ['Full Name', 'Student ID', 'Email']
            df = df[column_order]
            
            # Save to Excel
            df.to_excel(filename, index=False, engine='openpyxl')
            print(f"\n✓ Results saved to {filename}")
            print(f"  Total students: {len(results)}")
            print(f"  Successfully retrieved data for: {sum(1 for r in results if r['Full Name'])} students")
        else:
            print("\nNo data to save")
    
    def run(self):
        """
        Main method to run the parser with manual login
        """
        try:
            # Start the driver
            if not self.start_driver():
                print("Failed to start WebDriver. Exiting.")
                return
            
            # Navigate to login page
            login_url = "https://banweb.cityu.edu.hk/pls/PROD/twgkpswd_cityu.P_WWWLogin"
            print(f"\nOpening login page: {login_url}")
            self.driver.get(login_url)
            
            # Wait for manual login
            if not self.wait_for_manual_login():
                print("User chose to exit or page verification failed.")
                return
            
            # Get student IDs from user
            print("\n" + "="*60)
            student_ids_input = input("Enter student IDs to search (comma-separated): ").strip()
            student_ids = [sid.strip() for sid in student_ids_input.split(',') if sid.strip()]
            
            if not student_ids:
                print("No student IDs provided. Exiting.")
                return
            
            print(f"\nWill search for {len(student_ids)} student(s): {', '.join(student_ids)}")
            
            # Perform searches
            results = self.search_multiple_students(student_ids)
            
            # Display summary
            print("\n" + "="*60)
            print("SEARCH SUMMARY")
            print("="*60)
            for result in results:
                status = f"{result['Full Name']} ({result['Student ID']}) - Email: {result['Email']}"
                print(status)
            
            # Save results
            save_option = input("\nSave results to Excel file? (y/n): ").lower()
            if save_option == 'y':
                filename = input("Enter filename (default: student_results.xlsx): ").strip()
                if not filename:
                    filename = "student_results.xlsx"
                if not filename.endswith('.xlsx'):
                    filename += '.xlsx'
                self.save_to_excel(results, filename)
            
        except KeyboardInterrupt:
            print("\n\nScript interrupted by user.")
        except Exception as e:
            print(f"\nUnexpected error: {e}")
        finally:
            self.close_driver()
            print("\nScript completed.")

if __name__ == "__main__":
    # Install required packages if needed
    import subprocess
    import sys
    
    required = ['selenium', 'pandas', 'webdriver-manager', 'openpyxl']
    for package in required:
        try:
            __import__(package.replace('-', '_'))
        except ImportError:
            print(f"Installing {package}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
    
    # Run the parser directly without mode selection
    parser = CityUStudentParser(headless=False)
    parser.run()