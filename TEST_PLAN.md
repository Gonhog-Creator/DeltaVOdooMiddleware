# DeltaV-Odoo Middleware: Test Plan & Validation

## Hosting Evaluation

### Railway Hobby Tier Assessment

**Verdict: YES - Excellent for development**

**Pros:**
- $5/month fixed cost with $5 included usage credits
- Generous resources: 48 vCPU / 48 GB RAM per service
- Up to 5 replicas for load testing
- 5 GB storage (sufficient for mapping DB)
- 30-day log retention (good for debugging)
- Managed PostgreSQL available
- Custom domains with automatic SSL
- GitHub integration with automatic deployments
- PR preview environments for testing changes
- Real-time metrics dashboard

**Cons:**
- Usage-based billing can exceed $5 if heavy usage
- Private networking only on Pro tier
- 72-hour deployment rollback window (vs 120h on Pro)

**Cost Estimation:**
- Base subscription: $5/month
- Included usage: $5/month
- Expected total: $5-15/month depending on traffic
- For development/testing: Should stay within $5-10 range

**Recommendation:** Use Railway Hobby Tier for development and staging. Consider upgrading to Pro ($20/month) for production if you need private networking, longer log retention, or priority support.

---

## Testing Strategy

### Phase 1: Middleware → Odoo Connection Testing

#### 1.1 Local Odoo Setup

**Option A: Docker (Recommended for development)**
```bash
# Start PostgreSQL
docker run -d -e POSTGRES_USER=odoo -e POSTGRES_PASSWORD=odoo \
  -e POSTGRES_DB=postgres --name db postgres:15

# Start Odoo 17
docker run -p 8069:8069 --name odoo --link db:db -t odoo:17
```

**Option B: Demo Odoo (Quick testing)**
```python
import xmlrpc.client
info = xmlrpc.client.ServerProxy('https://demo.odoo.com/start').start()
url, db, username, password = info['host'], info['database'], info['user'], info['password']
```

#### 1.2 Connection Validation Script

Create `test_odoo_connection.py`:
```python
import xmlrpc.client
import os

def test_odoo_connection():
    """Test basic Odoo XML-RPC connectivity"""
    
    # Configuration
    ODOO_URL = os.getenv('ODOO_URL', 'http://localhost:8069')
    ODOO_DB = os.getenv('ODOO_DB', 'odoo_test')
    ODOO_USER = os.getenv('ODOO_USER', 'admin')
    ODOO_PASSWORD = os.getenv('ODOO_PASSWORD', 'admin')
    
    print(f"Testing connection to: {ODOO_URL}")
    
    # Test 1: Version check (no authentication required)
    try:
        common = xmlrpc.client.ServerProxy(f'{ODOO_URL}/xmlrpc/2/common')
        version = common.version()
        print(f"✓ Odoo version: {version}")
    except Exception as e:
        print(f"✗ Version check failed: {e}")
        return False
    
    # Test 2: Authentication
    try:
        uid = common.authenticate(ODOO_DB, ODOO_USER, ODOO_PASSWORD, {})
        if not uid:
            print("✗ Authentication failed: Invalid credentials")
            return False
        print(f"✓ Authenticated as uid: {uid}")
    except Exception as e:
        print(f"✗ Authentication failed: {e}")
        return False
    
    # Test 3: Simple read operation
    try:
        models = xmlrpc.client.ServerProxy(f'{ODOO_URL}/xmlrpc/2/object')
        partners = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            'res.partner', 'search_read',
            [[['is_company', '=', True]]],
            {'fields': ['name', 'email'], 'limit': 5}
        )
        print(f"✓ Found {len(partners)} companies")
        for p in partners:
            print(f"  - {p['name']}")
    except Exception as e:
        print(f"✗ Read operation failed: {e}")
        return False
    
    # Test 4: Write operation (create test partner)
    try:
        test_partner_id = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            'res.partner', 'create',
            [{'name': 'Test Middleware Partner', 'is_company': True}]
        )
        print(f"✓ Created test partner with ID: {test_partner_id}")
        
        # Cleanup
        models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            'res.partner', 'unlink',
            [[test_partner_id]]
        )
        print("✓ Cleaned up test partner")
    except Exception as e:
        print(f"✗ Write operation failed: {e}")
        return False
    
    print("\n✓ All Odoo connection tests passed")
    return True

if __name__ == '__main__':
    test_odoo_connection()
```

#### 1.3 JSON-RPC Alternative Test

Create `test_odoo_jsonrpc.py`:
```python
import urllib.request
import json
import random
import os

def json_rpc(url, method, params):
    """Execute JSON-RPC call to Odoo"""
    data = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
        "id": random.randint(0, 1000000000)
    }
    req = urllib.request.Request(
        url=url,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"}
    )
    reply = json.loads(urllib.request.urlopen(req).read().decode('UTF-8'))
    if reply.get("error"):
        raise Exception(reply["error"])
    return reply["result"]

def test_json_rpc():
    """Test Odoo JSON-RPC connectivity"""
    
    ODOO_URL = os.getenv('ODOO_URL', 'http://localhost:8069')
    ODOO_DB = os.getenv('ODOO_DB', 'odoo_test')
    ODOO_USER = os.getenv('ODOO_USER', 'admin')
    ODOO_PASSWORD = os.getenv('ODOO_PASSWORD', 'admin')
    
    url = f"{ODOO_URL}/jsonrpc"
    
    print(f"Testing JSON-RPC to: {url}")
    
    # Test authentication
    try:
        uid = json_rpc(url, "call", {
            "service": "common",
            "method": "login",
            "args": [ODOO_DB, ODOO_USER, ODOO_PASSWORD]
        })
        print(f"✓ JSON-RPC authenticated as uid: {uid}")
    except Exception as e:
        print(f"✗ JSON-RPC authentication failed: {e}")
        return False
    
    print("✓ JSON-RPC connection test passed")
    return True

if __name__ == '__main__':
    test_json_rpc()
```

---

### Phase 2: Middleware → DeltaV Connection Testing

#### 2.1 Middleware Health Check

```bash
# Test health endpoint
curl http://localhost:5000/v1/health

# Expected response:
# {
#   "status": "healthy",
#   "odoo_version": "17.0",
#   "odoo_connected": true,
#   "timestamp": "2026-07-07T12:00:00Z"
# }
```

#### 2.2 Authentication Flow Test

Create `test_middleware_auth.sh`:
```bash
#!/bin/bash

MIDDLEWARE_URL=${MIDDLEWARE_URL:-"http://localhost:5000"}
API_KEY=${API_KEY:-"test_api_key"}

echo "Testing middleware authentication..."

# Get JWT token
TOKEN_RESPONSE=$(curl -s -X POST ${MIDDLEWARE_URL}/v1/auth/token \
  -H "Content-Type: application/json" \
  -d "{\"api_key\":\"${API_KEY}\"}")

echo "Token response: ${TOKEN_RESPONSE}"

# Extract token
TOKEN=$(echo ${TOKEN_RESPONSE} | jq -r '.access_token')

if [ "$TOKEN" == "null" ] || [ -z "$TOKEN" ]; then
  echo "✗ Failed to obtain token"
  exit 1
fi

echo "✓ Obtained token: ${TOKEN:0:20}..."

# Test token validity
curl -s -X GET ${MIDDLEWARE_URL}/v1/health \
  -H "Authorization: Bearer ${TOKEN}"

echo ""
echo "✓ Authentication test passed"
```

#### 2.3 Full API Flow Test

Create `test_middleware_api.py`:
```python
import requests
import json
import os

class MiddlewareTestClient:
    def __init__(self):
        self.base_url = os.getenv('MIDDLEWARE_URL', 'http://localhost:5000/v1')
        self.api_key = os.getenv('API_KEY', 'test_api_key')
        self.token = None
        self.headers = {}
    
    def authenticate(self):
        """Obtain JWT token"""
        resp = requests.post(
            f"{self.base_url}/auth/token",
            json={"api_key": self.api_key}
        )
        resp.raise_for_status()
        self.token = resp.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
        print(f"✓ Authenticated")
        return True
    
    def test_contact_crud(self):
        """Test contact creation and retrieval"""
        # Create contact
        contact_data = {
            "external_ref": "TEST-CONTACT-001",
            "name": "Test Company Inc",
            "is_company": True,
            "email": "test@example.com",
            "country_code": "US"
        }
        
        resp = requests.post(
            f"{self.base_url}/contacts",
            json=contact_data,
            headers=self.headers
        )
        resp.raise_for_status()
        result = resp.json()
        print(f"✓ Contact created: {result}")
        
        # Read contact
        resp = requests.get(
            f"{self.base_url}/contacts/TEST-CONTACT-001",
            headers=self.headers
        )
        resp.raise_for_status()
        contact = resp.json()
        print(f"✓ Contact retrieved: {contact['name']}")
        
        # Update contact (idempotency test)
        contact_data["email"] = "updated@example.com"
        resp = requests.post(
            f"{self.base_url}/contacts",
            json=contact_data,
            headers=self.headers
        )
        resp.raise_for_status()
        result = resp.json()
        assert result["status"] == "updated"
        print(f"✓ Contact updated (idempotency verified)")
        
        return True
    
    def test_product_crud(self):
        """Test product creation with variants"""
        # Simple product
        product_data = {
            "external_ref": "TEST-PROD-001",
            "name": "Test Widget",
            "type": "product",
            "list_price": 99.99,
            "standard_price": 50.00
        }
        
        resp = requests.post(
            f"{self.base_url}/products",
            json=product_data,
            headers=self.headers
        )
        resp.raise_for_status()
        result = resp.json()
        print(f"✓ Product created: {result}")
        
        # Product with variants
        variant_data = {
            "external_ref": "TEST-PROD-002",
            "name": "Test T-Shirt",
            "type": "product",
            "list_price": 29.99,
            "attributes": [
                {"name": "Size", "values": ["S", "M", "L"]},
                {"name": "Color", "values": ["Red", "Blue"]}
            ]
        }
        
        resp = requests.post(
            f"{self.base_url}/products",
            json=variant_data,
            headers=self.headers
        )
        resp.raise_for_status()
        result = resp.json()
        print(f"✓ Product with variants created: {result['variants_count']} variants")
        
        return True
    
    def test_bom_crud(self):
        """Test BOM creation"""
        bom_data = {
            "external_ref": "TEST-BOM-001",
            "product_external_ref": "TEST-PROD-001",
            "product_qty": 1.0,
            "lines": [
                {"product_external_ref": "TEST-PROD-002", "product_qty": 2.0}
            ]
        }
        
        resp = requests.post(
            f"{self.base_url}/boms",
            json=bom_data,
            headers=self.headers
        )
        resp.raise_for_status()
        result = resp.json()
        print(f"✓ BOM created: {result}")
        
        return True
    
    def test_payment_creation(self):
        """Test payment creation and reconciliation"""
        payment_data = {
            "external_ref": "TEST-PAY-001",
            "payment_type": "inbound",
            "partner_type": "customer",
            "partner_external_ref": "TEST-CONTACT-001",
            "amount": 199.99,
            "currency_id": 2,
            "payment_date": "2026-07-07",
            "journal_external_ref": "BANK-US-01",
            "matched_invoices": [
                {"invoice_external_ref": "INV-001", "amount": 199.99}
            ]
        }
        
        resp = requests.post(
            f"{self.base_url}/payments",
            json=payment_data,
            headers=self.headers
        )
        resp.raise_for_status()
        result = resp.json()
        print(f"✓ Payment created: {result}")
        
        return True
    
    def run_all_tests(self):
        """Run complete test suite"""
        print("=" * 60)
        print("Middleware API Test Suite")
        print("=" * 60)
        
        try:
            self.authenticate()
            self.test_contact_crud()
            self.test_product_crud()
            self.test_bom_crud()
            self.test_payment_creation()
            
            print("\n" + "=" * 60)
            print("✓ All API tests passed")
            print("=" * 60)
            return True
        except Exception as e:
            print(f"\n✗ Test failed: {e}")
            return False

if __name__ == '__main__':
    client = MiddlewareTestClient()
    success = client.run_all_tests()
    exit(0 if success else 1)
```

---

### Phase 3: End-to-End Integration Testing

#### 3.1 E2E Test Script

Create `test_e2e_integration.py`:
```python
import requests
import xmlrpc.client
import os
import time

class E2ETestSuite:
    def __init__(self):
        # Middleware config
        self.middleware_url = os.getenv('MIDDLEWARE_URL', 'http://localhost:5000/v1')
        self.api_key = os.getenv('API_KEY', 'test_api_key')
        
        # Odoo config
        self.odoo_url = os.getenv('ODOO_URL', 'http://localhost:8069')
        self.odoo_db = os.getenv('ODOO_DB', 'odoo_test')
        self.odoo_user = os.getenv('ODOO_USER', 'admin')
        self.odoo_password = os.getenv('ODOO_PASSWORD', 'admin')
        
        self.token = None
        self.odoo_uid = None
        self.test_prefix = f"E2E-{int(time.time())}"
    
    def setup(self):
        """Initialize connections"""
        # Authenticate with middleware
        resp = requests.post(
            f"{self.middleware_url}/auth/token",
            json={"api_key": self.api_key}
        )
        resp.raise_for_status()
        self.token = resp.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
        
        # Authenticate with Odoo
        common = xmlrpc.client.ServerProxy(f'{self.odoo_url}/xmlrpc/2/common')
        self.odoo_uid = common.authenticate(
            self.odoo_db, self.odoo_user, self.odoo_password, {}
        )
        if not self.odoo_uid:
            raise Exception("Odoo authentication failed")
        
        print("✓ Setup complete")
    
    def cleanup(self):
        """Clean up test data from Odoo"""
        models = xmlrpc.client.ServerProxy(f'{self.odoo_url}/xmlrpc/2/object')
        
        # Find and delete test records
        partners = models.execute_kw(
            self.odoo_db, self.odoo_uid, self.odoo_password,
            'res.partner', 'search',
            [[['name', 'like', self.test_prefix]]]
        )
        if partners:
            models.execute_kw(
                self.odoo_db, self.odoo_uid, self.odoo_password,
                'res.partner', 'unlink',
                [partners]
            )
            print(f"✓ Cleaned up {len(partners)} test partners")
    
    def test_contact_flow(self):
        """Test: DeltaV → Middleware → Odoo → Verification"""
        external_ref = f"{self.test_prefix}-CONTACT"
        
        # Step 1: DeltaV sends contact via middleware
        contact_data = {
            "external_ref": external_ref,
            "name": f"{self.test_prefix} Company",
            "is_company": True,
            "email": "e2e-test@example.com"
        }
        
        resp = requests.post(
            f"{self.middleware_url}/contacts",
            json=contact_data,
            headers=self.headers
        )
        resp.raise_for_status()
        middleware_result = resp.json()
        print(f"✓ Middleware created contact: odoo_id={middleware_result['odoo_id']}")
        
        # Step 2: Verify in Odoo directly
        models = xmlrpc.client.ServerProxy(f'{self.odoo_url}/xmlrpc/2/object')
        odoo_contact = models.execute_kw(
            self.odoo_db, self.odoo_uid, self.odoo_password,
            'res.partner', 'read',
            [[middleware_result['odoo_id']]],
            {'fields': ['name', 'email', 'is_company']}
        )
        
        assert odoo_contact[0]['name'] == contact_data['name']
        assert odoo_contact[0]['email'] == contact_data['email']
        print(f"✓ Verified in Odoo: {odoo_contact[0]['name']}")
        
        # Step 3: Test idempotency (send same external_ref again)
        resp = requests.post(
            f"{self.middleware_url}/contacts",
            json=contact_data,
            headers=self.headers
        )
        resp.raise_for_status()
        result = resp.json()
        assert result['status'] == 'updated'
        assert result['odoo_id'] == middleware_result['odoo_id']
        print("✓ Idempotency verified")
        
        return True
    
    def test_product_flow(self):
        """Test: Product creation with variant generation"""
        external_ref = f"{self.test_prefix}-PROD"
        
        product_data = {
            "external_ref": external_ref,
            "name": f"{self.test_prefix} Widget",
            "type": "product",
            "list_price": 149.99,
            "attributes": [
                {"name": "Size", "values": ["S", "M"]}
            ]
        }
        
        resp = requests.post(
            f"{self.middleware_url}/products",
            json=product_data,
            headers=self.headers
        )
        resp.raise_for_status()
        result = resp.json()
        print(f"✓ Product created: {result['variants_count']} variants")
        
        # Verify in Odoo
        models = xmlrpc.client.ServerProxy(f'{self.odoo_url}/xmlrpc/2/object')
        template = models.execute_kw(
            self.odoo_db, self.odoo_uid, self.odoo_password,
            'product.template', 'read',
            [[result['odoo_template_id']]],
            {'fields': ['name', 'list_price']}
        )
        
        assert template[0]['name'] == product_data['name']
        print(f"✓ Verified template in Odoo")
        
        return True
    
    def test_mapping_persistence(self):
        """Test: Verify external_ref → odoo_id mapping is stored"""
        external_ref = f"{self.test_prefix}-MAP"
        
        # Create contact
        contact_data = {
            "external_ref": external_ref,
            "name": f"{self.test_prefix} Mapping Test",
            "is_company": True
        }
        
        resp = requests.post(
            f"{self.middleware_url}/contacts",
            json=contact_data,
            headers=self.headers
        )
        resp.raise_for_status()
        odoo_id = resp.json()['odoo_id']
        
        # Retrieve via external_ref
        resp = requests.get(
            f"{self.middleware_url}/contacts/{external_ref}",
            headers=self.headers
        )
        resp.raise_for_status()
        contact = resp.json()
        
        assert contact['odoo_id'] == odoo_id
        print(f"✓ Mapping persistence verified: {external_ref} → {odoo_id}")
        
        return True
    
    def test_error_handling(self):
        """Test: Invalid payloads and error responses"""
        # Test missing required field
        invalid_contact = {
            "external_ref": "INVALID-001"
            # Missing 'name' field
        }
        
        resp = requests.post(
            f"{self.middleware_url}/contacts",
            json=invalid_contact,
            headers=self.headers
        )
        
        assert resp.status_code == 400
        error = resp.json()
        assert 'error' in error
        print(f"✓ Error handling verified: {error['error']['code']}")
        
        # Test non-existent external_ref read
        resp = requests.get(
            f"{self.middleware_url}/contacts/NONEXISTENT",
            headers=self.headers
        )
        
        assert resp.status_code == 404
        print("✓ 404 handling verified")
        
        return True
    
    def run_suite(self):
        """Run complete E2E test suite"""
        print("=" * 60)
        print("End-to-End Integration Test Suite")
        print("=" * 60)
        
        try:
            self.setup()
            
            self.test_contact_flow()
            self.test_product_flow()
            self.test_mapping_persistence()
            self.test_error_handling()
            
            print("\n" + "=" * 60)
            print("✓ All E2E tests passed")
            print("=" * 60)
            
            return True
        except Exception as e:
            print(f"\n✗ E2E test failed: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            self.cleanup()

if __name__ == '__main__':
    suite = E2ETestSuite()
    success = suite.run_suite()
    exit(0 if success else 1)
```

---

## Validation Checklist

### Pre-Deployment Validation

- [ ] Environment variables configured (ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD, JWT_SECRET)
- [ ] Mapping database schema created and migrations run
- [ ] Odoo user has appropriate permissions (read/write on res.partner, product.template, mrp.bom, account.payment)
- [ ] API keys generated and stored securely
- [ ] SSL/TLS certificates configured (production)
- [ ] Health check endpoint returns healthy status
- [ ] Log aggregation configured
- [ ] Monitoring and alerting setup

### Functional Validation

- [ ] Authentication flow (API key → JWT)
- [ ] Contact CRUD operations
- [ ] Product CRUD with variants
- [ ] BOM creation with line items
- [ ] Payment creation and reconciliation
- [ ] Mapping persistence (external_ref → odoo_id)
- [ ] Idempotency on all write operations
- [ ] Error responses with Spanish messages
- [ ] Request ID propagation in logs

### Integration Validation

- [ ] Middleware → Odoo XML-RPC connectivity
- [ ] Middleware → Odoo JSON-RPC fallback
- [ ] DeltaV → Middleware REST API
- [ ] Middleware → DeltaV webhooks (if applicable)
- [ ] Reverse status endpoints (production orders, inventory, payments)
- [ ] Retry logic for failed Odoo calls
- [ ] Dead-letter queue for failed events

### Performance Validation

- [ ] Load test with 100 concurrent requests
- [ ] Response time < 500ms for 95th percentile
- [ ] Memory usage stable under load
- [ ] No memory leaks after 24h run
- [ ] Database connection pooling works
- [ ] Rate limiting enforced

### Security Validation

- [ ] No hardcoded credentials in code
- [ ] API keys rotated regularly
- [ ] JWT tokens expire appropriately
- [ ] Input validation on all endpoints
- [ ] SQL injection protection
- [ ] XSS protection
- [ ] CORS configured correctly
- [ ] HTTPS only in production

---

## Deployment Testing

### Railway Deployment Steps

1. **Prepare Repository**
   ```bash
   # Ensure Dockerfile exists
   # Ensure requirements.txt is complete
   # Ensure .env.example is documented
   ```

2. **Configure Railway Project**
   - Create new project on Railway
   - Add PostgreSQL service
   - Add middleware service from GitHub
   - Configure environment variables

3. **Environment Variables**
   ```
   ODOO_URL=https://your-odoo-instance.com
   ODOO_DB=production_db
   ODOO_USER=middleware_user
   ODOO_PASSWORD=secure_password
   JWT_SECRET=your_jwt_secret
   DATABASE_URL=postgresql://user:pass@host:port/db
   FLASK_ENV=production
   ```

4. **Deploy and Test**
   ```bash
   # Railway auto-deploys on push
   # Monitor deployment logs
   # Test health endpoint
   curl https://your-app.railway.app/v1/health
   ```

5. **Run Test Suite**
   ```bash
   # Set environment variables for Railway instance
   export MIDDLEWARE_URL=https://your-app.railway.app/v1
   export API_KEY=your_test_key
   
   python test_e2e_integration.py
   ```

### Staging Environment

- Create separate Railway project for staging
- Use staging Odoo instance
- Run full test suite before each production deployment
- Enable PR preview environments for testing changes

### Production Rollout

1. Deploy to staging
2. Run full E2E test suite
3. Verify health checks
4. Monitor logs for errors
5. Gradual traffic rollout (if using multiple replicas)
6. Monitor metrics closely for first 24 hours

---

## Monitoring & Observability

### Key Metrics to Track

- Request rate (requests/second)
- Response time (p50, p95, p99)
- Error rate (4xx, 5xx)
- Odoo RPC call latency
- Database query time
- Mapping cache hit rate
- Queue depth (if using Redis)
- Memory and CPU usage

### Logging Strategy

- Structured JSON logs
- Request ID in all log entries
- Log level: DEBUG (dev), INFO (staging), WARN (production)
- Include external_ref and odoo_id in all business logic logs
- Log all Odoo RPC calls with parameters and response times
- Log all errors with stack traces

### Alerting Thresholds

- Error rate > 1% for 5 minutes
- Response time p95 > 1s for 5 minutes
- Odoo connection failure rate > 5%
- Database connection pool exhaustion
- Memory usage > 80%
- Queue depth > 1000 (if using Redis)

---

## Troubleshooting Guide

### Common Issues

**Middleware cannot connect to Odoo**
- Verify ODOO_URL is correct and accessible
- Check Odoo is running and XML-RPC is enabled
- Verify network connectivity (firewall, security groups)
- Check Odoo user credentials and permissions

**Mapping not persisting**
- Verify DATABASE_URL is correct
- Check database schema matches expected structure
- Verify database user has write permissions
- Check for database connection errors in logs

**High latency on requests**
- Check Odoo performance (slow queries, locks)
- Verify network latency between middleware and Odoo
- Check middleware resource usage (CPU, memory)
- Review database query performance

**Webhooks not delivered to DeltaV**
- Verify DELTAV_WEBHOOK_URL is correct
- Check DeltaV webhook signature verification
- Review retry queue for failed events
- Check network connectivity to DeltaV

---

## Test Execution Summary

### Local Development
```bash
# Start Odoo locally
docker-compose up -d odoo postgres

# Set environment variables
export ODOO_URL=http://localhost:8069
export ODOO_DB=odoo_dev
export ODOO_USER=admin
export ODOO_PASSWORD=admin

# Run connection tests
python test_odoo_connection.py
python test_odoo_jsonrpc.py

# Start middleware
python viewer.py

# Run API tests
python test_middleware_api.py

# Run E2E tests
python test_e2e_integration.py
```

### Railway Staging
```bash
# Set Railway environment variables
export MIDDLEWARE_URL=https://your-staging.railway.app/v1
export API_KEY=staging_key

# Run E2E tests against staging
python test_e2e_integration.py
```

### Continuous Integration
```yaml
# .github/workflows/test.yml
name: Test Suite
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:15
      odoo:
        image: odoo:17
    steps:
      - uses: actions/checkout@v3
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run connection tests
        run: python test_odoo_connection.py
      - name: Run E2E tests
        run: python test_e2e_integration.py
```

---

## Document Version History

- v1.0 (2026-07-07): Initial test plan and validation document
