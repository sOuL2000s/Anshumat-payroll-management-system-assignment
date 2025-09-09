import os
import json
import asyncio
import secrets
from datetime import datetime, timedelta
from typing import Optional, List, Literal, Dict, Any

from fastapi import FastAPI, Depends, HTTPException, status, WebSocket, WebSocketDisconnect
from fastapi.security import OAuth2PasswordBearer
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
from jose import JWTError, jwt
import redis.asyncio as redis
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# --- Configuration ---
SECRET_KEY = os.getenv("SECRET_KEY", "your-super-secret-key-please-change-it")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7 # 7 days
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

# --- FastAPI App Setup ---
app = FastAPI(
    title="Payroll Management System API",
    description="Full-stack demo assignment for a Payroll Management System.",
    version="1.0.0"
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Adjust as needed for your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Redis Connection & Helpers ---
redis_client: Optional[redis.Redis] = None

@app.on_event("startup")
async def startup_event():
    global redis_client
    redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
    try:
        await redis_client.ping()
        print(f"Connected to Redis at {REDIS_HOST}:{REDIS_PORT}")
    except redis.exceptions.ConnectionError as e:
        print(f"Could not connect to Redis: {e}")
        # Optionally exit or raise an error if Redis is critical for startup

    await seed_demo_admin_user()

@app.on_event("shutdown")
async def shutdown_event():
    if redis_client:
        await redis_client.close()
        print("Redis connection closed.")

async def _get_next_id(key: str) -> str:
    """Generates a unique ID for an entity."""
    return str(await redis_client.incr(f"{key}:id_counter"))

async def _save_obj(key_prefix: str, obj_id: str, data: Dict[str, Any]):
    """Saves an object to Redis as a Hash."""
    await redis_client.hset(f"{key_prefix}:{obj_id}", mapping=data)

async def _get_obj(key_prefix: str, obj_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves an object from Redis Hash."""
    data = await redis_client.hgetall(f"{key_prefix}:{obj_id}")
    return data if data else None

async def _get_all_objs(key_prefix: str) -> List[Dict[str, Any]]:
    """Retrieves all objects of a given prefix by scanning keys. (Potentially slow for many items)"""
    keys = []
    cursor = 0
    while True:
        cursor, new_keys = await redis_client.scan(cursor, match=f"{key_prefix}:*", count=100)
        keys.extend(new_keys)
        if cursor == 0:
            break
    
    pipeline = redis_client.pipeline()
    for key in keys:
        pipeline.hgetall(key)
    
    results = await pipeline.execute()
    return [res for res in results if res] # Filter out empty results

async def _delete_obj(key_prefix: str, obj_id: str):
    """Deletes an object from Redis."""
    await redis_client.delete(f"{key_prefix}:{obj_id}")

async def _add_to_user_list(user_id: str, list_key: str, item_id: str):
    """Adds an item ID to a user's set (e.g., salary slips, expenses)."""
    await redis_client.sadd(f"user:{user_id}:{list_key}", item_id)

async def _remove_from_user_list(user_id: str, list_key: str, item_id: str):
    """Removes an item ID from a user's set."""
    await redis_client.srem(f"user:{user_id}:{list_key}", item_id)

async def _get_user_list_items(user_id: str, list_key: str, item_prefix: str) -> List[Dict[str, Any]]:
    """Retrieves all objects associated with a user from a set."""
    item_ids = await redis_client.smembers(f"user:{user_id}:{list_key}")
    if not item_ids:
        return []
    
    pipeline = redis_client.pipeline()
    for item_id in item_ids:
        pipeline.hgetall(f"{item_prefix}:{item_id}")
    
    results = await pipeline.execute()
    return [res for res in results if res]

# --- Security & Authentication ---
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user_from_token(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user_data = await _get_obj("user", user_id)
    if user_data is None:
        raise credentials_exception
    
    return UserOut(**user_data) # Convert dict to Pydantic model

async def admin_required(current_user: 'UserOut' = Depends(get_current_user_from_token)):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operation not permitted for this role"
        )
    return current_user

async def employee_required(current_user: 'UserOut' = Depends(get_current_user_from_token)):
    if current_user.role != "employee":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operation not permitted for this role"
        )
    return current_user

# --- Pydantic Models ---
class UserBase(BaseModel):
    email: EmailStr
    role: Literal["admin", "employee"] = "employee"

class UserCreate(UserBase):
    password: str

class UserOut(UserBase):
    id: str
    created_at: str

    class Config:
        json_encoders = {datetime: lambda dt: dt.isoformat()}

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserOut

class TokenData(BaseModel):
    sub: Optional[str] = None

class SalarySlipBase(BaseModel):
    employee_id: str
    employee_email: EmailStr # Store email for easy display without extra lookup
    amount: float
    pay_period_start: str # YYYY-MM-DD
    pay_period_end: str   # YYYY-MM-DD
    notes: Optional[str] = None

class SalarySlipCreate(SalarySlipBase):
    pass

class SalarySlipUpdate(SalarySlipBase):
    pass

class SalarySlipOut(SalarySlipBase):
    id: str
    created_at: str
    updated_at: Optional[str] = None

class ExpenseBase(BaseModel):
    employee_id: str
    employee_email: EmailStr
    amount: float
    description: str
    date: str # YYYY-MM-DD
    status: Literal["pending", "approved", "rejected"] = "pending"

class ExpenseCreate(ExpenseBase):
    pass

class ExpenseUpdate(ExpenseBase):
    # For employee to update before approval
    amount: Optional[float] = None
    description: Optional[str] = None
    date: Optional[str] = None

class ExpenseStatusUpdate(BaseModel):
    status: Literal["approved", "rejected"]

class ExpenseOut(ExpenseBase):
    id: str
    created_at: str
    updated_at: Optional[str] = None

# --- Demo User Seeding ---
async def seed_demo_admin_user():
    demo_email = "hire-me@anshumat.org"
    demo_password = "HireMe@2025!"
    
    existing_user_id = await redis_client.hget(f"user:email_to_id", demo_email)

    if not existing_user_id:
        user_id = await _get_next_id("user")
        hashed_password = get_password_hash(demo_password)
        now = datetime.utcnow().isoformat()
        
        user_data = UserOut(
            id=user_id,
            email=demo_email,
            role="admin",
            created_at=now
        ).dict()
        user_data['hashed_password'] = hashed_password # Store hash separately

        await _save_obj("user", user_id, user_data)
        await redis_client.hset(f"user:email_to_id", demo_email, user_id)
        print(f"Demo admin user '{demo_email}' seeded.")
    else:
        print(f"Demo admin user '{demo_email}' already exists.")


# --- WebSocket Manager for Notifications ---
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {} # user_id: WebSocket

    async def connect(self, websocket: WebSocket, user_id: str):
        await websocket.accept()
        self.active_connections[user_id] = websocket
        print(f"WebSocket connected for user: {user_id}")

    def disconnect(self, user_id: str):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
            print(f"WebSocket disconnected for user: {user_id}")

    async def send_personal_message(self, message: str, user_id: str):
        if user_id in self.active_connections:
            try:
                await self.active_connections[user_id].send_json({"message": message, "timestamp": datetime.utcnow().isoformat()})
            except RuntimeError as e: # Catch websocket closed unexpectedly
                print(f"Error sending to user {user_id}: {e}")
                self.disconnect(user_id) # Consider disconnecting if send fails

    async def broadcast(self, message: str):
        for user_id, connection in self.active_connections.items():
            try:
                await connection.send_json({"message": message, "timestamp": datetime.utcnow().isoformat()})
            except RuntimeError as e:
                print(f"Error broadcasting to user {user_id}: {e}")
                self.disconnect(user_id)


manager = ConnectionManager()

# Background task for Redis Pub/Sub
async def redis_listener():
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("payroll_notifications")
    print("Subscribed to Redis channel 'payroll_notifications'")
    while True:
        try:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message and message['data']:
                try:
                    data = json.loads(message['data'])
                    notification_type = data.get("type")
                    user_id = data.get("user_id")
                    admin_id = data.get("admin_id") # For admin specific notifications
                    message_text = data.get("message")

                    if notification_type == "expense_status_update" and user_id:
                        await manager.send_personal_message(message_text, user_id)
                    elif notification_type == "new_salary_slip" and user_id:
                        await manager.send_personal_message(message_text, user_id)
                    elif notification_type == "new_expense_submission" and admin_id:
                        # Find all admin users and send to them
                        admin_users = await _get_all_objs("user") # This will iterate all users. Could optimize.
                        for user in admin_users:
                            if user.get("role") == "admin":
                                await manager.send_personal_message(message_text, user.get("id"))
                    elif notification_type == "broadcast": # General broadcast for all connected users
                         await manager.broadcast(message_text)
                except json.JSONDecodeError:
                    print(f"Failed to decode JSON from Redis: {message['data']}")
            await asyncio.sleep(0.01) # Small sleep to prevent busy-waiting
        except redis.exceptions.ConnectionError as e:
            print(f"Redis Pub/Sub connection error: {e}. Reconnecting...")
            await asyncio.sleep(5) # Wait before attempting to reconnect
            pubsub = redis_client.pubsub()
            await pubsub.subscribe("payroll_notifications")
        except Exception as e:
            print(f"An unexpected error occurred in Redis listener: {e}")

@app.on_event("startup")
async def start_redis_listener():
    asyncio.create_task(redis_listener())

@app.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str):
    await manager.connect(websocket, user_id)
    try:
        while True:
            # Keep connection alive, can add heartbeat or ignore messages
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(user_id)
    except Exception as e:
        print(f"WebSocket error for user {user_id}: {e}")
        manager.disconnect(user_id)


# --- API Endpoints ---

@app.get("/", summary="Health Check")
async def read_root():
    return {"message": "Payroll Management System API is running!"}

# --- Authentication Endpoints ---
@app.post("/auth/signup", response_model=Token, summary="Register a new user (Admin/Employee)")
async def signup(user: UserCreate):
    user_id_by_email = await redis_client.hget(f"user:email_to_id", user.email)
    if user_id_by_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    new_user_id = await _get_next_id("user")
    hashed_password = get_password_hash(user.password)
    now = datetime.utcnow().isoformat()

    user_data_to_store = user.dict()
    user_data_to_store.pop("password") # Don't store plain password
    user_data_to_store.update({
        "id": new_user_id,
        "hashed_password": hashed_password,
        "created_at": now
    })
    
    await _save_obj("user", new_user_id, user_data_to_store)
    await redis_client.hset(f"user:email_to_id", user.email, new_user_id)

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": new_user_id, "role": user.role}, expires_delta=access_token_expires
    )
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserOut(**{k: v for k, v in user_data_to_store.items() if k != 'hashed_password'})
    )


@app.post("/auth/login", response_model=Token, summary="Login a user and return JWT token")
async def login(user_login: UserLogin):
    user_id = await redis_client.hget(f"user:email_to_id", user_login.email)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect email or password"
        )
    
    user_data = await _get_obj("user", user_id)
    if not user_data or not verify_password(user_login.password, user_data["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect email or password"
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user_id, "role": user_data["role"]}, expires_delta=access_token_expires
    )
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserOut(**{k: v for k, v in user_data.items() if k != 'hashed_password'})
    )

@app.get("/auth/me", response_model=UserOut, summary="Get current user profile")
async def get_current_user_profile(current_user: UserOut = Depends(get_current_user_from_token)):
    return current_user

# --- Salary Slip Endpoints (Admin Only) ---
@app.post("/salary-slip", response_model=SalarySlipOut, summary="Admin: Create a new salary slip")
async def create_salary_slip(
    salary_slip: SalarySlipCreate,
    admin: UserOut = Depends(admin_required)
):
    employee_user_id = await redis_client.hget(f"user:email_to_id", salary_slip.employee_email)
    if not employee_user_id:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Ensure the employee_id in the payload matches the resolved ID
    if salary_slip.employee_id != employee_user_id:
        raise HTTPException(status_code=400, detail="Employee ID mismatch with email")

    slip_id = await _get_next_id("salary_slip")
    now = datetime.utcnow().isoformat()
    
    salary_slip_data = salary_slip.dict()
    salary_slip_data.update({
        "id": slip_id,
        "created_at": now,
        "updated_at": now,
    })

    await _save_obj("salary_slip", slip_id, salary_slip_data)
    await _add_to_user_list(employee_user_id, "salary_slips_ids", slip_id)
    
    # Notify employee
    notification_msg = {
        "type": "new_salary_slip",
        "user_id": employee_user_id,
        "message": f"A new salary slip has been issued for period {salary_slip.pay_period_start} to {salary_slip.pay_period_end}!"
    }
    await redis_client.publish("payroll_notifications", json.dumps(notification_msg))

    return SalarySlipOut(**salary_slip_data)

@app.put("/salary-slip/{salary_slip_id}", response_model=SalarySlipOut, summary="Admin: Update an existing salary slip")
async def update_salary_slip(
    salary_slip_id: str,
    salary_slip_update: SalarySlipUpdate,
    admin: UserOut = Depends(admin_required)
):
    existing_slip = await _get_obj("salary_slip", salary_slip_id)
    if not existing_slip:
        raise HTTPException(status_code=404, detail="Salary slip not found")

    employee_user_id = await redis_client.hget(f"user:email_to_id", salary_slip_update.employee_email)
    if not employee_user_id or employee_user_id != existing_slip['employee_id']:
        raise HTTPException(status_code=400, detail="Employee email or ID mismatch with existing slip")

    updated_data = salary_slip_update.dict(exclude_unset=True)
    updated_data["updated_at"] = datetime.utcnow().isoformat()

    # Apply updates to existing_slip
    existing_slip.update(updated_data)

    await _save_obj("salary_slip", salary_slip_id, existing_slip)
    
    # Notify employee
    notification_msg = {
        "type": "new_salary_slip", # Reusing new_salary_slip type for updates too
        "user_id": existing_slip['employee_id'],
        "message": f"Your salary slip for period {existing_slip['pay_period_start']} to {existing_slip['pay_period_end']} has been updated!"
    }
    await redis_client.publish("payroll_notifications", json.dumps(notification_msg))

    return SalarySlipOut(**existing_slip)

@app.get("/admin/salary-slips", response_model=List[SalarySlipOut], summary="Admin: View all salary slips")
async def get_all_salary_slips(admin: UserOut = Depends(admin_required)):
    return [SalarySlipOut(**slip) for slip in await _get_all_objs("salary_slip")]

@app.get("/admin/expenses", response_model=List[ExpenseOut], summary="Admin: View all expenses for approval")
async def get_all_expenses(admin: UserOut = Depends(admin_required)):
    all_expenses = await _get_all_objs("expense")
    # Sort by creation date or status to prioritize pending
    return sorted([ExpenseOut(**e) for e in all_expenses], key=lambda x: (x.status != 'pending', x.created_at), reverse=True)

@app.put("/admin/expense/{expense_id}/status", response_model=ExpenseOut, summary="Admin: Approve or reject an expense")
async def update_expense_status(
    expense_id: str,
    status_update: ExpenseStatusUpdate,
    admin: UserOut = Depends(admin_required)
):
    existing_expense = await _get_obj("expense", expense_id)
    if not existing_expense:
        raise HTTPException(status_code=404, detail="Expense not found")
    
    if existing_expense["status"] != "pending":
        raise HTTPException(status_code=400, detail=f"Expense is already {existing_expense['status']}. Cannot update.")

    existing_expense["status"] = status_update.status
    existing_expense["updated_at"] = datetime.utcnow().isoformat()
    await _save_obj("expense", expense_id, existing_expense)

    # Notify employee
    notification_msg = {
        "type": "expense_status_update",
        "user_id": existing_expense['employee_id'],
        "message": f"Your expense for {existing_expense['description']} on {existing_expense['date']} has been {status_update.status}!"
    }
    await redis_client.publish("payroll_notifications", json.dumps(notification_msg))

    return ExpenseOut(**existing_expense)

# --- Employee Endpoints ---
@app.get("/salary-slip", response_model=List[SalarySlipOut], summary="Employee: View own salary slips")
async def get_my_salary_slips(current_user: UserOut = Depends(employee_required)):
    return [
        SalarySlipOut(**slip) 
        for slip in await _get_user_list_items(current_user.id, "salary_slips_ids", "salary_slip")
    ]

@app.post("/expense", response_model=ExpenseOut, summary="Employee: Submit a new expense")
async def submit_expense(
    expense: ExpenseCreate,
    current_user: UserOut = Depends(employee_required)
):
    if expense.employee_id != current_user.id or expense.employee_email != current_user.email:
        raise HTTPException(status_code=403, detail="Cannot submit expense for another user")
    
    expense_id = await _get_next_id("expense")
    now = datetime.utcnow().isoformat()
    
    expense_data = expense.dict()
    expense_data.update({
        "id": expense_id,
        "created_at": now,
        "updated_at": now,
        "status": "pending" # Always pending on creation
    })

    await _save_obj("expense", expense_id, expense_data)
    await _add_to_user_list(current_user.id, "expense_ids", expense_id)
    
    # Notify admin about new expense
    # For a simple demo, we assume the demo admin user ID is the primary admin to notify
    # In a real app, you'd fetch all admins or a specific finance admin.
    admin_user_id_for_notif = await redis_client.hget(f"user:email_to_id", "hire-me@anshumat.org")
    if admin_user_id_for_notif:
        notification_msg = {
            "type": "new_expense_submission",
            "admin_id": admin_user_id_for_notif,
            "message": f"New expense submission from {current_user.email} for {expense.description}!"
        }
        await redis_client.publish("payroll_notifications", json.dumps(notification_msg))

    return ExpenseOut(**expense_data)

@app.get("/expense", response_model=List[ExpenseOut], summary="Employee: View own expense history")
async def get_my_expenses(current_user: UserOut = Depends(employee_required)):
    return [
        ExpenseOut(**expense)
        for expense in await _get_user_list_items(current_user.id, "expense_ids", "expense")
    ]

# Additional endpoint to fetch all users (for admin to assign salary slips)
@app.get("/admin/users", response_model=List[UserOut], summary="Admin: Get all users")
async def get_all_users(admin: UserOut = Depends(admin_required)):
    all_users = await _get_all_objs("user")
    return [UserOut(**{k: v for k, v in user.items() if k != 'hashed_password'}) for user in all_users]
