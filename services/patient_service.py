"""
================================================================================
CVS IAS Application - Patient Service
================================================================================
Service for patient management in CommonWell.

Based on CommonWell Specification V4.4:
- Section 8.3: Patient Management
- Section 8.4: Patient Identification and Linking
- Section 11.1: IAS Patient Registration

Features:
- Create patient (with IAL-2 alternative identifier)
- Get patient by ID
- Update patient
- Delete patient
- Get patient links

Usage:
    from services.patient_service import PatientService
    from config import CommonWellConfig
    
    config = CommonWellConfig()
    patient_service = PatientService(config)
    
    # Create IAS patient
    result = patient_service.create_patient(patient)
================================================================================
"""

import json
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
import uuid

from config import CommonWellConfig
from models.patient import Patient, PatientIdentifier
from services.jwt_service import JWTService
from services.commonwell_client import CommonWellClient, CommonWellClientError


logger = logging.getLogger(__name__)


class PatientServiceError(Exception):
    """Exception raised by Patient Service."""
    
    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        response: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class PatientService:
    """
    Service for patient management in CommonWell.
    
    From Spec Section 8.3:
    "The Patient Management REST endpoint is used by Participating 
    Organizations to register patients... The system automatically 
    checks to see if a Patient exists based on the Patient ID, Org ID, 
    and Assigning Authority."
    
    For IAS (Section 11.1):
    "All IAS patients MUST be ID proofed by a third-party service to 
    NIST IAL2 or greater... CommonWell requires that an Alternative 
    Identifier be provided in addition to the local patient identifier."
    """
    
    def __init__(self, config: CommonWellConfig):
        """
        Initialize Patient Service.
        
        Args:
            config: CommonWell configuration
        """
        self.config = config
        self.jwt_service = JWTService(config)
        self.client = CommonWellClient(config)
    
    def _get_jwt_token(self) -> str:
        """Get JWT token for API requests."""
        return self.jwt_service.create_ias_token()
    
    def create_patient(self, patient: Patient) -> Dict[str, Any]:
        """
        Create or update a patient in CommonWell.
        
        From Spec Section 8.3.1:
        POST /v2/org/{OrgId}/Patient
        
        "This endpoint is used to Create or Update a Patient's demographics 
        in the MPI using the local patient identifier."
        
        Args:
            patient: Patient object to create
        
        Returns:
            Response from CommonWell API
        
        Raises:
            PatientServiceError: If creation fails
        """
        logger.info(f"Creating patient: {patient.get_official_identifier().value}")
        
        # Validate patient has IAL-2 identifier for IAS
        if not patient.has_ial2_identifier():
            logger.warning(
                "Patient does not have IAL-2 alternative identifier. "
                "This is required for IAS operations."
            )
        
        # Get JWT token
        jwt_token = self._get_jwt_token()
        
        # Build endpoint
        endpoint = f"/v2/org/{self.config.org_oid}/Patient"
        
        # Convert patient to dict
        patient_data = patient.to_dict()
        
        logger.debug(f"Patient data: {json.dumps(patient_data, indent=2)}")
        
        # Make request
        try:
            response = self.client.post(endpoint, jwt_token, patient_data)
            
            if response.status_code in [200, 201]:
                logger.info("Patient created successfully")
                try:
                    return response.json()
                except:
                    return {"status": "created"}
            
            elif response.status_code == 400:
                error_msg = "Bad Request - Check patient object format"
                try:
                    error_detail = response.json()
                except:
                    error_detail = response.text
                raise PatientServiceError(
                    f"{error_msg}: {error_detail}",
                    status_code=400,
                    response=error_detail
                )
            
            elif response.status_code == 401:
                raise PatientServiceError(
                    "Authentication failed - Check JWT and certificate",
                    status_code=401
                )
            
            elif response.status_code == 403:
                raise PatientServiceError(
                    "Forbidden - Check organization permissions",
                    status_code=403
                )
            
            elif response.status_code == 409:
                logger.info("Patient already exists (conflict)")
                try:
                    return response.json()
                except:
                    return {"status": "exists"}
            
            else:
                raise PatientServiceError(
                    f"Unexpected status: {response.status_code}",
                    status_code=response.status_code
                )
                
        except CommonWellClientError as e:
            raise PatientServiceError(str(e))
    
    def get_patient(
        self,
        patient_id: str,
        assigning_authority_oid: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get a patient from CommonWell by ID.
        
        From Spec Section 8.3.2:
        GET /v2/org/{OrgId}/Patient/{PatientID}
        
        Args:
            patient_id: Local patient identifier
            assigning_authority_oid: Assigning authority OID (default from config)
        
        Returns:
            Patient data if found, None if not found
        
        Raises:
            PatientServiceError: If request fails (other than 404)
        """
        aa_oid = assigning_authority_oid or self.config.assigning_authority_id
        
        logger.info(f"Getting patient: {patient_id}")
        
        # Format patient ID
        formatted_id = CommonWellClient.format_patient_id(patient_id, aa_oid)
        
        # Get JWT token
        jwt_token = self._get_jwt_token()
        
        # Build endpoint
        endpoint = f"/v2/org/{self.config.org_oid}/Patient/{formatted_id}"
        
        # Make request
        try:
            response = self.client.get(endpoint, jwt_token)
            
            if response.status_code == 200:
                logger.info("Patient found")
                return response.json()
            
            elif response.status_code == 404:
                logger.info("Patient not found")
                return None
            
            elif response.status_code == 401:
                raise PatientServiceError(
                    "Authentication failed",
                    status_code=401
                )
            
            else:
                raise PatientServiceError(
                    f"Unexpected status: {response.status_code}",
                    status_code=response.status_code
                )
                
        except CommonWellClientError as e:
            raise PatientServiceError(str(e))
    
    def delete_patient(
        self,
        patient_id: str,
        assigning_authority_oid: Optional[str] = None
    ) -> bool:
        """
        Delete a patient from CommonWell.
        
        From Spec Section 8.3.3:
        DELETE /v2/org/{OrgId}/Patient/{PatientID}
        
        "This operation marks the patient as inactive with respect to the 
        given Organization, and removes all patient links associated with it."
        
        Args:
            patient_id: Local patient identifier
            assigning_authority_oid: Assigning authority OID (default from config)
        
        Returns:
            True if deleted successfully
        
        Raises:
            PatientServiceError: If deletion fails
        """
        aa_oid = assigning_authority_oid or self.config.assigning_authority_id
        
        logger.info(f"Deleting patient: {patient_id}")
        
        # Format patient ID
        formatted_id = CommonWellClient.format_patient_id(patient_id, aa_oid)
        
        # Get JWT token
        jwt_token = self._get_jwt_token()
        
        # Build endpoint
        endpoint = f"/v2/org/{self.config.org_oid}/Patient/{formatted_id}"
        
        # Make request
        try:
            response = self.client.delete(endpoint, jwt_token)
            
            if response.status_code in [200, 204]:
                logger.info("Patient deleted successfully")
                return True
            
            elif response.status_code == 404:
                logger.warning("Patient not found (may already be deleted)")
                return True
            
            else:
                raise PatientServiceError(
                    f"Unexpected status: {response.status_code}",
                    status_code=response.status_code
                )
                
        except CommonWellClientError as e:
            raise PatientServiceError(str(e))
    
    def get_patient_links(
        self,
        patient_id: str,
        assigning_authority_oid: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get patient links (confirmed LOLA 2 matches).
        
        From Spec Section 8.4.1:
        GET /v2/org/{OrgId}/PatientLink/{PatientID}
        
        "The result of the query will include local and remote patient's 
        links that are autolinked by the rules engine or manually linked.
        The links returned are confirmed links of LOLA 2 or higher."
        
        For IAS (Section 11.3.1):
        Only autolinking creates LOLA 2 links for IAS patients.
        Manual linking is NOT allowed.
        
        Args:
            patient_id: Local patient identifier
            assigning_authority_oid: Assigning authority OID (default from config)
        
        Returns:
            Patient links data
        """
        aa_oid = assigning_authority_oid or self.config.assigning_authority_id
        
        logger.info(f"Getting patient links: {patient_id}")
        
        # Format patient ID
        formatted_id = CommonWellClient.format_patient_id(patient_id, aa_oid)
        
        # Get JWT token
        jwt_token = self._get_jwt_token()
        
        # Build endpoint
        endpoint = f"/v2/org/{self.config.org_oid}/PatientLink/{formatted_id}"
        
        # Make request
        try:
            response = self.client.get(endpoint, jwt_token)
            
            if response.status_code == 200:
                data = response.json()
                patients = data.get("Patients", [])
                logger.info(f"Found {len(patients)} linked patient(s)")
                return data
            
            elif response.status_code == 404:
                logger.info("Patient not found")
                return {"Patients": []}
            
            else:
                raise PatientServiceError(
                    f"Unexpected status: {response.status_code}",
                    status_code=response.status_code
                )
                
        except CommonWellClientError as e:
            raise PatientServiceError(str(e))
    
    def get_probable_links(
        self,
        patient_id: str,
        assigning_authority_oid: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get probable links (LOLA 1 - probabilistic matches).
        
        From Spec Section 8.4.2:
        GET /v2/org/{OrgId}/ProbableLink/{PatientID}
        
        NOTE FOR IAS (Section 11.3.1):
        "Manual linking via the probabilistic matching workflow MUST NOT 
        be used for this use case."
        
        Args:
            patient_id: Local patient identifier
            assigning_authority_oid: Assigning authority OID (default from config)
        
        Returns:
            Probable links data
        """
        aa_oid = assigning_authority_oid or self.config.assigning_authority_id
        
        logger.info(f"Getting probable links: {patient_id}")
        
        # Format patient ID
        formatted_id = CommonWellClient.format_patient_id(patient_id, aa_oid)
        
        # Get JWT token
        jwt_token = self._get_jwt_token()
        
        # Build endpoint
        endpoint = f"/v2/org/{self.config.org_oid}/ProbableLink/{formatted_id}"
        
        # Make request
        try:
            response = self.client.get(endpoint, jwt_token)
            
            if response.status_code == 200:
                data = response.json()
                patients = data.get("Patients", [])
                logger.info(f"Found {len(patients)} probable match(es)")
                return data
            
            elif response.status_code == 404:
                return {"Patients": []}
            
            else:
                raise PatientServiceError(
                    f"Unexpected status: {response.status_code}",
                    status_code=response.status_code
                )
                
        except CommonWellClientError as e:
            raise PatientServiceError(str(e))
    
    def create_test_patient(self) -> Dict[str, Any]:
        """
        Create a test patient with mock IAL-2 identifier.
        
        This creates a patient with fake data and a mock CLEAR ID
        for testing API connectivity without real CLEAR integration.
        
        WARNING: This patient will NOT work for actual IAS operations.
        
        Returns:
            Tuple of (patient_id, API response)
        """
        # Generate unique patient ID
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        patient_id = f"TEST-IAS-{timestamp}"
        
        logger.info(f"Creating test patient: {patient_id}")
        
        # Create test patient with mock data
        patient = Patient.create_test_patient(
            patient_id=patient_id,
            assigning_authority_oid=self.config.assigning_authority_id,
            mock_clear_oid=self.config.mock_clear_oid,
            mock_clear_name=self.config.mock_clear_name
        )
        
        # Create patient
        result = self.create_patient(patient)
        
        return {
            "patient_id": patient_id,
            "response": result,
            "patient": patient.to_dict()
        }
    
    def search_patients_by_demographics(
        self,
        first_name: str,
        last_name: str,
        dob: str,
        zip_code: str,
        gender: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search for patients by demographics.
        
        From Spec Section 8.4.1:
        GET /v2/org/{OrgId}/PatientLink?fname={fname}&lname={lname}&dob={dob}&zip={zip}
        
        Args:
            first_name: First name (required)
            last_name: Last name (required)
            dob: Date of birth yyyy-mm-dd (required)
            zip_code: ZIP code (required)
            gender: Gender M/F/O/U (optional)
        
        Returns:
            Search results
        """
        logger.info(f"Searching patients: {first_name} {last_name}")
        
        # Get JWT token
        jwt_token = self._get_jwt_token()
        
        # Build endpoint with query parameters
        endpoint = f"/v2/org/{self.config.org_oid}/PatientLink"
        params = {
            "fname": first_name,
            "lname": last_name,
            "dob": dob,
            "zip": zip_code
        }
        if gender:
            params["gender"] = gender
        
        # Make request
        try:
            response = self.client.get(endpoint, jwt_token, params=params)
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"Search returned {len(data.get('Patients', []))} result(s)")
                return data
            
            else:
                raise PatientServiceError(
                    f"Unexpected status: {response.status_code}",
                    status_code=response.status_code
                )
                
        except CommonWellClientError as e:
            raise PatientServiceError(str(e))
