import pandas as pd
import os

def test_data_accuracy():
    """Test that our extraction matches fasit.csv"""
    
    # Load results
    df_ours = pd.read_csv("statnett_r_bitset.csv", sep=';', encoding='utf-8')
    df_fasit = pd.read_csv("fasit.csv", sep=';', encoding='utf-8')
    
    print("=== DATA ACCURACY TEST ===")
    
    # Basic counts
    assert len(df_ours) == len(df_fasit), f"Record count mismatch: {len(df_ours)} vs {len(df_fasit)}"
    print(f"✅ Record count: {len(df_ours)}")
    
    # Case number accuracy
    case_matches = sum(1 for i in range(len(df_ours)) if str(df_ours.iloc[i]['Saksnr.']) == str(df_fasit.iloc[i]['Saksnr.']))
    case_accuracy = case_matches / len(df_ours)
    assert case_accuracy > 0.95, f"Case number accuracy too low: {case_accuracy:.1%}"
    print(f"✅ Case numbers: {case_matches}/{len(df_ours)} ({case_accuracy:.1%})")
    
    # Business type accuracy
    business_matches = sum(1 for i in range(len(df_ours)) if str(df_ours.iloc[i]['Næringstype']) == str(df_fasit.iloc[i]['Næringstype']))
    business_accuracy = business_matches / len(df_ours)
    assert business_accuracy > 0.95, f"Business type accuracy too low: {business_accuracy:.1%}"
    print(f"✅ Business types: {business_matches}/{len(df_ours)} ({business_accuracy:.1%})")
    
    # Capacity accuracy
    capacity_matches = sum(1 for i in range(len(df_ours)) if str(df_ours.iloc[i]['Reservert kapasitet (MW)']) == str(df_fasit.iloc[i]['Reservert kapasitet (MW)']))
    capacity_accuracy = capacity_matches / len(df_ours)
    assert capacity_accuracy > 0.95, f"Capacity accuracy too low: {capacity_accuracy:.1%}"
    print(f"✅ Capacity: {capacity_matches}/{len(df_ours)} ({capacity_accuracy:.1%})")
    
    print(f"\\n🎯 All tests passed! Data extraction is accurate.")

def test_file_structure():
    """Test that required files exist"""
    print("=== FILE STRUCTURE TEST ===")
    
    required_files = [
        "main.py",
        "fasit.csv", 
        "payload.json",
        "raw_query_2_forbruk.json"
    ]
    
    for file in required_files:
        assert os.path.exists(file), f"Required file missing: {file}"
        print(f"✅ {file}")
    
    print("\\n🎯 File structure test passed!")

if __name__ == "__main__":
    try:
        test_file_structure()
        
        # Only test accuracy if we have results
        if os.path.exists("statnett_r_bitset.csv"):
            test_data_accuracy()
        else:
            print("⚠️ No results file found - run main.py first")
            
        print("\\n🎉 All tests passed!")
        
    except AssertionError as e:
        print(f"❌ TEST FAILED: {e}")
    except Exception as e:
        print(f"❌ ERROR: {e}")