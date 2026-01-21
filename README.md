# HubSpot Contact Sync

Syncs contact data from AWS API to HubSpot using batch upsert. Handles duplicates automatically - safe to run multiple times.

## Quick Start

### 1. Setup Virtual Environment (Recommended)
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment
```bash
cp env.example .env
```

Edit `.env` with your credentials:
```env
AWS_API_URL=https://l0hefgbbla.execute-api.us-east-1.amazonaws.com/prod/contacts
AWS_BEARER_TOKEN=token
HUBSPOT_ACCESS_TOKEN=pat-na1-xxxxxxxxxxxxxxxxxxxxxxxx
```

### 4. Get HubSpot Access Token
1. Go to **Settings → Integrations → Private Apps**
2. Create or select a private app
3. Set scopes: `crm.objects.contacts.read` and `crm.objects.contacts.write`
4. Copy the access token from the **Auth** tab
5. Add to `.env` as `HUBSPOT_ACCESS_TOKEN`

### 5. Run
```bash
python main.py
```

## What It Does

- Fetches contacts from AWS API
- Maps fields to HubSpot properties
- Batch upserts to HubSpot (creates new or updates existing by email)
- Validates sync success

## Data Mapping

| AWS API | HubSpot |
|---------|---------|
| `email` | `email` (required) |
| `first_name` | `firstname` |
| `last_name` | `lastname` |
| `phone_number` | `phone` |
| `gender` | `gender` |

Contacts without email are skipped.

## Requirements

- Python 3.7+
- HubSpot Private App with read/write contact permissions

## Troubleshooting

**Missing environment variables**: Ensure `.env` file exists with all required variables.

**Invalid access token**: Verify token from Private Apps → Auth tab and that the app is active.

**Sync errors**: Check that Private App has `crm.objects.contacts.read` and `crm.objects.contacts.write` scopes.

## Security

- Never commit `.env` file (already in `.gitignore`)
- Store all credentials in environment variables only

## Support

For questions or issues, please open an issue on GitHub
