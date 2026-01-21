#!/usr/bin/env python3
"""
Integrate IQ - HubSpot Contact Sync Application
Fetches contact data from AWS API and syncs it to HubSpot.
"""

import os
import sys
import json
import requests
from typing import List, Dict, Any
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class AWSAPIClient:
    """Client for fetching contact data from AWS API."""
    
    def __init__(self, api_url: str, bearer_token: str):
        self.api_url = api_url
        self.bearer_token = bearer_token
        self.headers = {
            "Authorization": f"Bearer {bearer_token}",
            "Content-Type": "application/json"
        }
    
    def fetch_contacts(self) -> List[Dict[str, Any]]:
        """Fetch all contacts from the AWS API."""
        try:
            response = requests.get(self.api_url, headers=self.headers, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching contacts from AWS API: {e}")
            sys.exit(1)


class HubSpotClient:
    """Client for syncing contacts to HubSpot using Private App access token."""
    
    def __init__(self, access_token: str):
        """
        Initialize HubSpot client with Private App access token.
        The access token should be in the format: pat-na1-xxxxxxxxxxxxxxxxxxxxxxxx
        """
        if not access_token:
            raise ValueError("access_token must be provided")
        
        self.access_token = access_token
        self.base_url = "https://api.hubapi.com"
        self.headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
    
    def map_aws_to_hubspot(self, aws_contact: Dict[str, Any]) -> Dict[str, Any]:
        """
        Map AWS API contact data to HubSpot contact properties.
        AWS API structure: id, first_name, last_name, email, gender, phone_number
        """
        # Map email (required for contact identification in HubSpot)
        # Skip contacts without email as they cannot be created/updated in HubSpot
        email = aws_contact.get("email")
        if not email:
            return None  # Will be filtered out
        
        hubspot_contact = {
            "idProperty": "email",
            "id": email,
            "properties": {
                "email": email
            }
        }
        
        # Map first name
        if aws_contact.get("first_name"):
            hubspot_contact["properties"]["firstname"] = aws_contact["first_name"]
        
        # Map last name
        if aws_contact.get("last_name"):
            hubspot_contact["properties"]["lastname"] = aws_contact["last_name"]
        
        # Map phone (AWS uses phone_number, HubSpot uses phone)
        if aws_contact.get("phone_number"):
            hubspot_contact["properties"]["phone"] = aws_contact["phone_number"]
        
        # Map gender (if HubSpot has a gender property)
        if aws_contact.get("gender"):
            hubspot_contact["properties"]["gender"] = aws_contact["gender"]
        
        return hubspot_contact
    
    def batch_upsert_contacts(self, contacts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Batch upsert contacts to HubSpot.
        This handles duplicate emails automatically by updating existing contacts.
        HubSpot batch upsert supports up to 100 contacts per request.
        """
        # Filter and map contacts (skip those without email)
        mapped_contacts = []
        skipped_count = 0
        
        for contact in contacts:
            mapped = self.map_aws_to_hubspot(contact)
            if mapped:
                mapped_contacts.append(mapped)
            else:
                skipped_count += 1
        
        if not mapped_contacts:
            print("No valid contacts to sync (all contacts missing email)")
            return {"results": []}
        
        # HubSpot batch limit is 100 contacts per request
        batch_size = 100
        all_results = []
        total_batches = (len(mapped_contacts) + batch_size - 1) // batch_size
        
        for i in range(0, len(mapped_contacts), batch_size):
            batch = mapped_contacts[i:i + batch_size]
            url = f"{self.base_url}/crm/v3/objects/contacts/batch/upsert"
            
            payload = {
                "inputs": batch
            }
            
            try:
                response = requests.post(
                    url,
                    headers=self.headers,
                    json=payload,
                    timeout=60
                )
                response.raise_for_status()
                batch_result = response.json()
                all_results.extend(batch_result.get("results", []))
            except requests.exceptions.RequestException as e:
                print(f"Error syncing batch to HubSpot: {e}")
                if hasattr(e, 'response') and e.response is not None:
                    print(f"Response: {e.response.text}")
                raise
        
        if skipped_count > 0:
            print(f"Skipped {skipped_count} contacts without email addresses")
        
        return {"results": all_results}
    
    def get_contact_by_email(self, email: str) -> Dict[str, Any]:
        """Get a contact by email address."""
        url = f"{self.base_url}/crm/v3/objects/contacts/{email}"
        params = {"idProperty": "email"}
        
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            if response.status_code == 404:
                return None
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching contact from HubSpot: {e}")
            return None
    
    def validate_contacts(self, sample_emails: List[str], expected_count: int) -> Dict[str, Any]:
        """
        Validate that contacts were successfully created/updated in HubSpot.
        Returns validation results.
        """
        validation_results = {
            "total_expected": expected_count,
            "sample_checked": len(sample_emails),
            "sample_found": 0,
            "sample_missing": []
        }
        
        # Check sample contacts
        for email in sample_emails[:5]:  # Check up to 5 sample contacts
            contact = self.get_contact_by_email(email)
            if contact:
                validation_results["sample_found"] += 1
            else:
                validation_results["sample_missing"].append(email)
        
        # Print brief validation result
        if validation_results["sample_found"] == validation_results["sample_checked"]:
            print(f"✓ Validation: {validation_results['sample_found']}/{validation_results['sample_checked']} sample contacts verified")
        else:
            print(f"⚠ Validation: {validation_results['sample_found']}/{validation_results['sample_checked']} sample contacts found")
        
        return validation_results


def main():
    """Main function to orchestrate the sync process."""
    # Get configuration from environment variables
    aws_api_url = os.getenv("AWS_API_URL")
    aws_bearer_token = os.getenv("AWS_BEARER_TOKEN")
    hubspot_access_token = os.getenv("HUBSPOT_ACCESS_TOKEN")
    
    # Validate required environment variables
    if not aws_api_url:
        print("Error: AWS_API_URL environment variable is required")
        sys.exit(1)
    
    if not aws_bearer_token:
        print("Error: AWS_BEARER_TOKEN environment variable is required")
        sys.exit(1)
    
    if not hubspot_access_token:
        print("Error: HUBSPOT_ACCESS_TOKEN environment variable is required")
        sys.exit(1)
    
    # Initialize clients
    aws_client = AWSAPIClient(aws_api_url, aws_bearer_token)
    hubspot_client = HubSpotClient(access_token=hubspot_access_token)
    
    # Fetch contacts from AWS
    print("Fetching contacts from AWS API...")
    aws_contacts = aws_client.fetch_contacts()
    print(f"Fetched {len(aws_contacts)} contacts")
    
    # Sync contacts to HubSpot
    print("Syncing to HubSpot...")
    try:
        result = hubspot_client.batch_upsert_contacts(aws_contacts)
        synced_count = len(result.get("results", []))
        
        # Calculate created vs updated
        created_count = 0
        updated_count = 0
        if result.get("results"):
            for r in result["results"]:
                created_at = r.get("createdAt")
                updated_at = r.get("updatedAt")
                
                if created_at and updated_at:
                    if created_at == updated_at:
                        created_count += 1
                    else:
                        try:
                            created_dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                            updated_dt = datetime.fromisoformat(updated_at.replace('Z', '+00:00'))
                            time_diff = abs((updated_dt - created_dt).total_seconds())
                            if time_diff <= 3:
                                created_count += 1
                            else:
                                updated_count += 1
                        except:
                            updated_count += 1
                else:
                    updated_count += 1
        
        print(f"Synced {synced_count} contacts (Created: {created_count}, Updated: {updated_count})")
        
        # Validate contacts by checking sample emails
        sample_emails = [c.get("email") for c in aws_contacts if c.get("email")][:5]
        if sample_emails:
            hubspot_client.validate_contacts(sample_emails, synced_count)
        
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
    
    print("Done.")


if __name__ == "__main__":
    main()
