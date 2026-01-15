"""
================================================================================
CVS IAS Application - CommonWell HTTP Client
================================================================================
HTTP client for CommonWell REST API with mTLS support.

Based on CommonWell Specification V4.4:
- Section 7.1: Transport Security (TLS)
- Section 7.1.1: X.509 Certificates for Authentication
- Section 8.1: Service Root URL

Features:
- mTLS (Mutual TLS) authentication
- JWT bearer token authorization
- Automatic retry with exponential backoff
- Request/response logging

Usage:
    from services.commonwell_client import CommonWellClient
    from config import CommonWellConfig
    
    config = CommonWellConfig()
    client = CommonWellClient(config)
    
    # Make authenticated request
    response = client.get("/v2/org/{org_id}/Patient", jwt_token)
================================================================================
"""

import json
import logging
import time
from typing import Optional, Dict, Any, Tuple
from urllib.parse import urljoin, quote
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import CommonWellConfig


logger = logging.getLogger(__name__)


class CommonWellClientError(Exception):
    """Exception raised by CommonWell client."""
    
    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        response_body: Optional[str] = None
    ):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class CommonWellClient:
    """
    HTTP client for CommonWell REST API.
    
    From Spec Section 7.1:
    "All communications with the CommonWell server are secured using 
    TLS 1.2 or greater. Client certificate authentication (mTLS) is 
    required for all requests."
    
    From Spec Section 7.5:
    "When making REST-based requests to the CommonWell server, an Edge System
    MUST include authorization claims in the form of a JWT bearer token in the
    Authorization HTTP Header of the request."
    """
    
    def __init__(self, config: CommonWellConfig):
        """
        Initialize CommonWell client.
        
        Args:
            config: CommonWell configuration
        """
        self.config = config
        self.base_url = config.base_url
        self._session = self._create_session()
    
    def _create_session(self) -> requests.Session:
        """Create requests session with retry configuration."""
        session = requests.Session()
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=self.config.max_retries,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS", "POST", "PUT", "DELETE"]
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        
        return session
    
    def _get_cert(self) -> Tuple[str, str]:
        """
        Get certificate tuple for mTLS (mutual TLS).
        
        Returns:
            Tuple of (certificate_path, private_key_path) for mTLS authentication
        
        Note: This uses the mTLS certificate, NOT the signing certificate.
        The mTLS certificate is used for TLS client authentication.
        The signing certificate is used for JWT signature (handled by JWTService).
        """
        return (self.config.mtls_certificate_path, self.config.mtls_private_key_path)
    
    def _get_headers(self, jwt_token: str) -> Dict[str, str]:
        """Get default headers with JWT authorization."""
        return {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
    
    def _log_request(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        body: Optional[Any] = None
    ):
        """Log request details."""
        logger.debug(f"Request: {method} {url}")
        logger.debug(f"Headers: {json.dumps(headers, indent=2)}")
        if body:
            logger.debug(f"Body: {json.dumps(body, indent=2)}")
    
    def _log_response(self, response: requests.Response):
        """Log response details."""
        logger.debug(f"Response Status: {response.status_code}")
        try:
            logger.debug(f"Response Body: {response.text[:500]}")
        except:
            pass
    
    def _make_request(
        self,
        method: str,
        endpoint: str,
        jwt_token: str,
        data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, str]] = None
    ) -> requests.Response:
        """
        Make an authenticated request to CommonWell API.
        
        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            endpoint: API endpoint (e.g., "/v2/org/{org_id}/Patient")
            jwt_token: JWT bearer token
            data: Request body (for POST/PUT)
            params: Query parameters
        
        Returns:
            Response object
        
        Raises:
            CommonWellClientError: If request fails
        """
        url = urljoin(self.base_url, endpoint)
        headers = self._get_headers(jwt_token)
        cert = self._get_cert()
        
        self._log_request(method, url, headers, data)
        
        try:
            response = self._session.request(
                method=method,
                url=url,
                headers=headers,
                json=data,
                params=params,
                cert=cert,
                timeout=self.config.request_timeout
            )
            
            self._log_response(response)
            
            return response
            
        except requests.exceptions.SSLError as e:
            raise CommonWellClientError(
                f"SSL/mTLS Error: {e}. "
                "Check certificate configuration and ensure cert is uploaded to portal."
            )
        except requests.exceptions.ConnectionError as e:
            raise CommonWellClientError(f"Connection Error: {e}")
        except requests.exceptions.Timeout as e:
            raise CommonWellClientError(f"Request Timeout: {e}")
        except Exception as e:
            raise CommonWellClientError(f"Request failed: {e}")
    
    def get(
        self,
        endpoint: str,
        jwt_token: str,
        params: Optional[Dict[str, str]] = None
    ) -> requests.Response:
        """
        Make GET request.
        
        Args:
            endpoint: API endpoint
            jwt_token: JWT bearer token
            params: Optional query parameters
        
        Returns:
            Response object
        """
        return self._make_request("GET", endpoint, jwt_token, params=params)
    
    def post(
        self,
        endpoint: str,
        jwt_token: str,
        data: Dict[str, Any],
        params: Optional[Dict[str, str]] = None
    ) -> requests.Response:
        """
        Make POST request.
        
        Args:
            endpoint: API endpoint
            jwt_token: JWT bearer token
            data: Request body
            params: Optional query parameters
        
        Returns:
            Response object
        """
        return self._make_request("POST", endpoint, jwt_token, data=data, params=params)
    
    def put(
        self,
        endpoint: str,
        jwt_token: str,
        data: Dict[str, Any],
        params: Optional[Dict[str, str]] = None
    ) -> requests.Response:
        """
        Make PUT request.
        
        Args:
            endpoint: API endpoint
            jwt_token: JWT bearer token
            data: Request body
            params: Optional query parameters
        
        Returns:
            Response object
        """
        return self._make_request("PUT", endpoint, jwt_token, data=data, params=params)
    
    def delete(
        self,
        endpoint: str,
        jwt_token: str,
        params: Optional[Dict[str, str]] = None
    ) -> requests.Response:
        """
        Make DELETE request.
        
        Args:
            endpoint: API endpoint
            jwt_token: JWT bearer token
            params: Optional query parameters
        
        Returns:
            Response object
        """
        return self._make_request("DELETE", endpoint, jwt_token, params=params)
    
    def test_health(self) -> bool:
        """
        Test basic connectivity to health endpoint.
        
        This tests HTTPS connectivity without authentication.
        
        Returns:
            True if endpoint is reachable
        """
        url = urljoin(self.base_url, "/healthz")
        
        try:
            response = requests.get(url, timeout=self.config.request_timeout)
            logger.info(f"Health check: {response.status_code}")
            return response.status_code in [200, 401]  # 401 is OK (auth required)
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False
    
    def test_mtls(self) -> bool:
        """
        Test mTLS connection.
        
        This tests certificate authentication without JWT.
        
        Returns:
            True if mTLS handshake succeeds
        """
        url = urljoin(self.base_url, "/healthz")
        cert = self._get_cert()
        
        try:
            response = requests.get(
                url,
                cert=cert,
                timeout=self.config.request_timeout
            )
            logger.info(f"mTLS test: {response.status_code}")
            return response.status_code in [200, 401]  # 401 is OK (JWT required)
        except requests.exceptions.SSLError as e:
            logger.error(f"mTLS test failed: {e}")
            return False
        except Exception as e:
            logger.error(f"mTLS test failed: {e}")
            return False
    
    def test_authentication(self, jwt_token: str) -> bool:
        """
        Test full authentication (mTLS + JWT).
        
        Args:
            jwt_token: JWT bearer token
        
        Returns:
            True if authentication succeeds
        """
        endpoint = f"/v2/org/{self.config.org_oid}/Patient"
        
        try:
            response = self.get(endpoint, jwt_token)
            logger.info(f"Auth test: {response.status_code}")
            # 200 = OK, 404 = OK (no patients), both indicate auth success
            return response.status_code in [200, 404]
        except CommonWellClientError as e:
            logger.error(f"Auth test failed: {e}")
            return False
    
    @staticmethod
    def format_patient_id(
        patient_id: str,
        assigning_authority_oid: str
    ) -> str:
        """
        Format patient ID for CommonWell API.
        
        From Spec Section 8.3.2:
        PatientID format: IdentifierValue^^^&PatientIdAssignAuthority&ISO
        
        Args:
            patient_id: Local patient identifier
            assigning_authority_oid: Assigning authority OID
        
        Returns:
            Formatted and URL-encoded patient ID
        """
        formatted = f"{patient_id}^^^&{assigning_authority_oid}&ISO"
        return quote(formatted, safe='')
