#!/usr/bin/env python3
"""
================================================================================
CVS IAS Application - CommonWell Integration
================================================================================
Main entry point for testing JWT creation and patient management.

Usage:
    # Run all tests
    python main.py
    
    # Create JWT only
    python main.py --jwt-only
    
    # Create test patient
    python main.py --create-patient
    
    # Run with debug logging
    python main.py --debug

Based on CommonWell Specification V4.4
================================================================================
"""

import argparse
import json
import logging
import sys
from datetime import datetime

from config import CommonWellConfig
from models.patient import Patient
from models.jwt_claims import JWTClaims, TEFCAExtension
from services.jwt_service import JWTService
from services.patient_service import PatientService
from services.commonwell_client import CommonWellClient
from utils.logging_config import setup_logging
from utils.patient_id_generator import PatientIdGenerator


def print_header(title: str):
    """Print a formatted header."""
    print()
    print("=" * 70)
    print(title)
    print("=" * 70)


def print_section(title: str):
    """Print a formatted section."""
    print()
    print("-" * 70)
    print(title)
    print("-" * 70)


def validate_config(config: CommonWellConfig) -> bool:
    """Validate configuration."""
    print_header("CONFIGURATION VALIDATION")
    
    errors = config.validate()
    
    print()
    print("Current Configuration:")
    print(f"   ORG_OID:               {config.org_oid}")
    print(f"   ASSIGNING_AUTHORITY:   {config.assigning_authority_id}")
    print(f"   ORG_NAME:              {config.org_name}")
    print(f"   PRIVATE_KEY_PATH:      {config.private_key_path}")
    print(f"   CERTIFICATE_PATH:      {config.certificate_path}")
    print(f"   BASE_URL:              {config.base_url}")
    print()
    print("   Note: Same certificate used for mTLS and JWT signing")
    print()
    
    if errors:
        print("❌ Configuration Errors:")
        for error in errors:
            print(f"   - {error}")
        return False
    
    print("✅ Configuration is valid")
    return True


def test_jwt_creation(config: CommonWellConfig) -> str:
    """Test JWT creation."""
    print_header("JWT CREATION")
    
    jwt_service = JWTService(config)
    
    # Create basic IAS JWT
    print_section("Creating IAS JWT (Basic)")
    token = jwt_service.create_ias_token()
    
    print(f"   ✅ JWT created ({len(token)} characters)")
    print()
    
    # Display token info
    info = jwt_service.get_token_info(token)
    
    print("JWT Header:")
    print(json.dumps(info["header"], indent=4))
    
    print()
    print("JWT Claims:")
    print(json.dumps(info["payload"], indent=4))
    
    print()
    print("Token Validation:")
    for key, value in info["claims"].items():
        print(f"   {key}: {value}")
    
    print()
    print("Token Timing:")
    print(f"   Not Before: {info['timing']['nbf']}")
    print(f"   Expires:    {info['timing']['exp']}")
    print(f"   Duration:   {info['timing']['duration_hours']:.1f} hours")
    print(f"   Valid Now:  {info['timing']['is_valid']}")
    
    # Validate token
    print_section("Validating JWT")
    validation = jwt_service.validate_token(token)
    
    if validation["valid"]:
        print("   ✅ JWT is valid")
    else:
        print("   ❌ JWT validation failed:")
        for error in validation["errors"]:
            print(f"      - {error}")
    
    if validation["warnings"]:
        print("   ⚠️ Warnings:")
        for warning in validation["warnings"]:
            print(f"      - {warning}")
    
    # Create JWT with mock TEFCA extension
    print_section("Creating IAS JWT with Mock TEFCA Extension")
    print("   ⚠️ WARNING: Mock token will NOT work with CommonWell validation!")
    
    tefca_token = jwt_service.create_ias_token_with_mock_tefca()
    tefca_info = jwt_service.get_token_info(tefca_token)
    
    print(f"   ✅ TEFCA JWT created ({len(tefca_token)} characters)")
    print(f"   Has TEFCA Extension: {tefca_info['claims']['has_tefca_extension']}")
    
    return token


def test_connection(config: CommonWellConfig, jwt_token: str) -> bool:
    """Test CommonWell connection."""
    print_header("CONNECTION TESTING")
    
    client = CommonWellClient(config)
    
    # Test health endpoint
    print_section("Test 1: Health Endpoint")
    health_ok = client.test_health()
    print(f"   {'✅' if health_ok else '❌'} Health endpoint")
    
    if not health_ok:
        return False
    
    # Test mTLS
    print_section("Test 2: mTLS Connection")
    mtls_ok = client.test_mtls()
    print(f"   {'✅' if mtls_ok else '❌'} mTLS handshake")
    
    if not mtls_ok:
        print()
        print("   mTLS failed. Check:")
        print("   - Certificate uploaded to CommonWell portal")
        print("   - Certificate is not expired")
        print("   - Private key matches certificate")
        return False
    
    # Test authentication
    print_section("Test 3: Full Authentication (mTLS + JWT)")
    auth_ok = client.test_authentication(jwt_token)
    print(f"   {'✅' if auth_ok else '❌'} Authentication")
    
    if not auth_ok:
        print()
        print("   Authentication failed. Check:")
        print("   - Certificate registered for signing in portal")
        print("   - Organization OID is correct")
        print("   - REQUEST purpose of use is enabled")
    
    return auth_ok


def create_test_patient(config: CommonWellConfig) -> dict:
    """Create a test patient."""
    print_header("TEST PATIENT CREATION")
    
    patient_service = PatientService(config)
    
    # Generate patient ID
    patient_id = PatientIdGenerator.generate_test_id()
    print(f"   Patient ID: {patient_id}")
    
    # Create test patient
    print_section("Creating Patient Object")
    
    patient = Patient.create_test_patient(
        patient_id=patient_id,
        assigning_authority_oid=config.assigning_authority_id,
        mock_clear_oid=config.mock_clear_oid,
        mock_clear_name=config.mock_clear_name
    )
    
    print()
    print("Patient Object:")
    print(json.dumps(patient.to_dict(), indent=4))
    
    # Create in CommonWell
    print_section("Sending to CommonWell API")
    
    try:
        result = patient_service.create_patient(patient)
        print()
        print("   ✅ Patient created successfully!")
        print()
        print("API Response:")
        print(json.dumps(result, indent=4))
        
        return {
            "success": True,
            "patient_id": patient_id,
            "patient": patient.to_dict(),
            "response": result
        }
        
    except Exception as e:
        print()
        print(f"   ❌ Patient creation failed: {e}")
        return {
            "success": False,
            "patient_id": patient_id,
            "error": str(e)
        }


def get_patient(config: CommonWellConfig, patient_id: str) -> dict:
    """Get a patient by ID."""
    print_header("GET PATIENT")
    
    patient_service = PatientService(config)
    
    print(f"   Patient ID: {patient_id}")
    
    try:
        result = patient_service.get_patient(patient_id)
        
        if result:
            print()
            print("   ✅ Patient found")
            print()
            print("Patient Data:")
            print(json.dumps(result, indent=4))
            return {"success": True, "patient": result}
        else:
            print()
            print("   ⚠️ Patient not found")
            return {"success": False, "error": "Patient not found"}
            
    except Exception as e:
        print()
        print(f"   ❌ Error: {e}")
        return {"success": False, "error": str(e)}


def get_patient_links(config: CommonWellConfig, patient_id: str) -> dict:
    """Get patient links."""
    print_header("PATIENT LINKS")
    
    patient_service = PatientService(config)
    
    print(f"   Patient ID: {patient_id}")
    
    try:
        result = patient_service.get_patient_links(patient_id)
        
        patients = result.get("Patients", [])
        print()
        print(f"   Found {len(patients)} linked patient(s)")
        
        if len(patients) > 1:
            print("   ✅ Patient has remote matches!")
        else:
            print("   ⚠️ Only local patient found")
            print("   Note: For IAS, remote matches require real IAL-2 verification")
        
        return {"success": True, "links": result}
        
    except Exception as e:
        print()
        print(f"   ❌ Error: {e}")
        return {"success": False, "error": str(e)}


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="CVS IAS CommonWell Integration Testing"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )
    parser.add_argument(
        "--jwt-only",
        action="store_true",
        help="Only test JWT creation"
    )
    parser.add_argument(
        "--create-patient",
        action="store_true",
        help="Create a test patient"
    )
    parser.add_argument(
        "--get-patient",
        metavar="ID",
        help="Get patient by ID"
    )
    parser.add_argument(
        "--get-links",
        metavar="ID",
        help="Get patient links by ID"
    )
    
    args = parser.parse_args()
    
    # Setup logging
    log_level = logging.DEBUG if args.debug else logging.INFO
    setup_logging(level=log_level)
    
    # Print header
    print()
    print("=" * 70)
    print("CVS IAS APPLICATION - COMMONWELL INTEGRATION")
    print("Testing WITHOUT CLEAR Integration")
    print("=" * 70)
    print()
    print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Load configuration
    config = CommonWellConfig()
    
    # Validate configuration
    if not validate_config(config):
        print()
        print("❌ Please update configuration and try again.")
        print()
        print("Configuration can be set via:")
        print("   1. Environment variables (CW_ORG_OID, CW_PRIVATE_KEY_PATH, etc.)")
        print("   2. .env file in project root")
        print("   3. Edit config.py directly")
        sys.exit(1)
    
    # Test JWT creation
    jwt_token = test_jwt_creation(config)
    
    if args.jwt_only:
        print()
        print("=" * 70)
        print("JWT CREATION COMPLETE")
        print("=" * 70)
        return
    
    # Test connection
    if not test_connection(config, jwt_token):
        print()
        print("❌ Connection test failed. Fix errors before proceeding.")
        sys.exit(1)
    
    # Handle specific commands
    if args.get_patient:
        get_patient(config, args.get_patient)
        return
    
    if args.get_links:
        get_patient_links(config, args.get_links)
        return
    
    if args.create_patient:
        result = create_test_patient(config)
        if result["success"]:
            # Get patient links
            get_patient_links(config, result["patient_id"])
        return
    
    # Default: create test patient
    result = create_test_patient(config)
    
    if result["success"]:
        # Get patient
        get_patient(config, result["patient_id"])
        
        # Get patient links
        get_patient_links(config, result["patient_id"])
    
    # Summary
    print()
    print("=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    print()
    print("   ✅ JWT Creation: PASS")
    print("   ✅ Connection: PASS")
    print(f"   {'✅' if result['success'] else '❌'} Patient Creation: {'PASS' if result['success'] else 'FAIL'}")
    print()
    print("   WHAT YOU TESTED:")
    print("   - JWT structure for IAS (REQUEST purpose of use)")
    print("   - Certificate authentication (mTLS)")
    print("   - Patient creation with mock IAL-2 identifier")
    print()
    print("   WHAT REQUIRES CLEAR:")
    print("   - Autolinking (creates LOLA 2 links)")
    print("   - Document query and retrieve")
    print("   - Full IAS patient access flow")
    print()
    if result.get("patient_id"):
        print(f"   Test Patient ID: {result['patient_id']}")
    print()
    print("=" * 70)
    print("TESTING COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
