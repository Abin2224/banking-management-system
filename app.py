# =====================================================
# BANKING MANAGEMENT SYSTEM - Main Application
# Tech Stack: Python Flask + PyMySQL + HTML/CSS
# =====================================================

from flask import Flask, render_template, request, redirect, url_for, session, flash
import pymysql
from functools import wraps
from tinydb import TinyDB, Query
from datetime import datetime, date

# NoSQL Database for Activity Logs
# VIVA: TinyDB is a document-oriented NoSQL database
# VIVA: Stores data as JSON documents in a file
# VIVA: No fixed schema - each document can have different fields
nosql_db = TinyDB('activity_log.json')
activity_log = nosql_db.table('logs')

def log_activity(action, user, details=None):
    """
    VIVA: This function logs every activity to NoSQL database
    VIVA: Each log entry can have different fields (schema-less)
    VIVA: This is why NoSQL is suitable - flexible structure
    """
    entry = {
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'action': action,
        'username': user,
    }
    if details:
        entry.update(details)  # Add whatever extra fields we want
    activity_log.insert(entry)

app = Flask(__name__)
app.secret_key = 'banking_secret_key_2026'

# =====================================================
# DATABASE CONNECTION
# VIVA: This function creates a new connection each time
# VIVA: We use pymysql with DictCursor so results come
#       as dictionaries like {'name': 'Rahul', 'balance': 50000}
# =====================================================
def get_db():
    return pymysql.connect(
        host="127.0.0.1",
        user="root",
        password="banking123",
        database="banking_system",
        port=3306,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False  # VIVA: We manually control COMMIT/ROLLBACK
    )


# =====================================================
# DECORATORS FOR ACCESS CONTROL
# VIVA: These ensure only authorized users access pages
# VIVA: If a customer tries to access manager page → blocked
# =====================================================
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login first', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if session.get('role') != role:
                flash('Unauthorized access', 'error')
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return decorated
    return decorator


# =====================================================
# HOME PAGE - Redirects to login
# =====================================================
@app.route('/')
def home():
    return redirect(url_for('login'))


# =====================================================
# LOGIN
# VIVA: Takes username and password from form
# VIVA: Checks against user_login table
# VIVA: Stores user info in SESSION (server-side storage)
# VIVA: Redirects based on role
# =====================================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db()
        cursor = conn.cursor()

        # VIVA: Parameterized query prevents SQL injection
        # VIVA: %s is a placeholder, actual values passed separately
        cursor.execute(
            "SELECT * FROM user_login WHERE username = %s AND password_hash = %s",
            (username, password)
        )
        user = cursor.fetchone()
        conn.close()

        if user:
            # VIVA: Storing user data in session
            session['user_id'] = user['login_id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['customer_id'] = user['customer_id']
            session['emp_id'] = user['emp_id']

            # Log to NoSQL
            log_activity('LOGIN', user['username'], {
                'role': user['role'],
                'login_id': user['login_id']
            })

            if user['role'] == 'customer':
                return redirect(url_for('customer_dashboard'))
            elif user['role'] == 'manager':
                return redirect(url_for('manager_dashboard'))
            elif user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid username or password', 'error')

    return render_template('login.html')


# =====================================================
# LOGOUT
# VIVA: Clears the session data
# =====================================================
@app.route('/logout')
def logout():
    username = session.get('username', 'unknown')
    log_activity('LOGOUT', username)
    session.clear()
    flash('Logged out successfully', 'success')
    return redirect(url_for('login'))


# =====================================================
#              CUSTOMER FEATURES
# =====================================================

# ----- CUSTOMER DASHBOARD -----
@app.route('/customer/dashboard')
@login_required
@role_required('customer')
def customer_dashboard():
    conn = get_db()
    cursor = conn.cursor()

    # Get customer name
    cursor.execute(
        "SELECT name FROM customer WHERE customer_id = %s",
        (session['customer_id'],)
    )
    customer = cursor.fetchone()
    conn.close()

    return render_template('customer_dashboard.html', customer=customer)


# ----- CHECK BALANCE -----
# VIVA: Uses JOIN across 3 tables - HOLDS, ACCOUNT, ACCOUNT_TYPE
# VIVA: WHERE filters by logged-in customer's ID from session
@app.route('/customer/balance')
@login_required
@role_required('customer')
def check_balance():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT a.account_number, a.balance, a.status, at.type_name, b.branch_name
        FROM account a
        JOIN holds h ON a.account_number = h.account_number
        JOIN account_type at ON a.type_id = at.type_id
        JOIN branch b ON a.branch_id = b.branch_id
        WHERE h.customer_id = %s
    """, (session['customer_id'],))

    accounts = cursor.fetchall()

    # Check if any account is frozen and get reason
    for acc in accounts:
        if acc['status'] == 'frozen':
            cursor.execute("""
                SELECT freeze_reason, frozen_date 
                FROM account_freeze_log 
                WHERE account_number = %s AND is_active = TRUE
            """, (acc['account_number'],))
            freeze_info = cursor.fetchone()
            if freeze_info:
                acc['freeze_reason'] = freeze_info['freeze_reason']
                acc['frozen_date'] = freeze_info['frozen_date']

    conn.close()
    return render_template('check_balance.html', accounts=accounts)


# ----- DEPOSIT -----
# VIVA: Only shows the form. All transaction logic moved to /api/deposit AJAX endpoint
@app.route('/customer/deposit', methods=['GET', 'POST'])
@login_required
@role_required('customer')
def deposit():
    conn = get_db()
    cursor = conn.cursor()

    # Get customer's accounts for dropdown
    cursor.execute("""
        SELECT a.account_number, a.balance, a.status
        FROM account a
        JOIN holds h ON a.account_number = h.account_number
        WHERE h.customer_id = %s
    """, (session['customer_id'],))
    accounts = cursor.fetchall()

    # POST is now handled by /api/deposit AJAX endpoint
    if request.method == 'POST':
        pass

    conn.close()
    return render_template('deposit.html', accounts=accounts)

# ----- WITHDRAW -----
# VIVA: Only shows the form. All transaction logic moved to /api/withdraw AJAX endpoint
@app.route('/customer/withdraw', methods=['GET', 'POST'])
@login_required
@role_required('customer')
def withdraw():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT a.account_number, a.balance, a.status
        FROM account a
        JOIN holds h ON a.account_number = h.account_number
        WHERE h.customer_id = %s
    """, (session['customer_id'],))
    accounts = cursor.fetchall()

    # POST is now handled by /api/withdraw AJAX endpoint
    if request.method == 'POST':
        pass

    conn.close()
    return render_template('withdraw.html', accounts=accounts)

# ----- TRANSFER -----
# VIVA: Only shows the form. All transaction logic moved to /api/transfer AJAX endpoint
@app.route('/customer/transfer', methods=['GET', 'POST'])
@login_required
@role_required('customer')
def transfer():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT a.account_number, a.balance, a.status
        FROM account a
        JOIN holds h ON a.account_number = h.account_number
        WHERE h.customer_id = %s
    """, (session['customer_id'],))
    accounts = cursor.fetchall()

    # POST is now handled by /api/transfer AJAX endpoint
    if request.method == 'POST':
        pass

    conn.close()
    return render_template('transfer.html', accounts=accounts)

# ----- APPLY FOR LOAN -----
@app.route('/customer/loan', methods=['GET', 'POST'])
@login_required
@role_required('customer')
def apply_loan():
    conn = get_db()
    cursor = conn.cursor()

    # Get customer accounts
    cursor.execute("""
        SELECT a.account_number, a.status
        FROM account a
        JOIN holds h ON a.account_number = h.account_number
        WHERE h.customer_id = %s
    """, (session['customer_id'],))
    accounts = cursor.fetchall()

    # Check if all accounts are frozen
    all_frozen = all(acc['status'] == 'frozen' for acc in accounts) if accounts else False

    if all_frozen:
        cursor.execute("""
            SELECT freeze_reason
            FROM account_freeze_log
            WHERE account_number = %s AND is_active = TRUE
            ORDER BY frozen_date DESC
            LIMIT 1
        """, (accounts[0]['account_number'],))
        freeze_info = cursor.fetchone()
        reason = freeze_info['freeze_reason'] if freeze_info else 'Contact your branch manager'
        conn.close()
        return render_template('apply_loan.html', frozen=True, reason=reason)

    if request.method == 'POST':
        loan_type = request.form['loan_type']
        amount = float(request.form['amount'])

        if amount <= 0:
            flash('Loan amount must be positive', 'error')
            conn.close()
            return render_template('apply_loan.html', frozen=False)

        rates = {
            'Home Loan': 8.50,
            'Personal Loan': 12.00,
            'Education Loan': 7.00,
            'Vehicle Loan': 9.50
        }
        interest_rate = rates.get(loan_type, 10.00)

        cursor.execute(
            "SELECT branch_id FROM customer WHERE customer_id = %s",
            (session['customer_id'],)
        )
        cust = cursor.fetchone()

        try:
            cursor.execute("""
                INSERT INTO loan (loan_type, amount, interest_rate, status, duration_years, paid_status, branch_id, customer_id)
                VALUES (%s, %s, %s, 'pending', 2, 'unpaid', %s, %s)
            """, (loan_type, amount, interest_rate, cust['branch_id'], session['customer_id']))

            conn.commit()
            flash('Loan application submitted successfully! Waiting for manager approval.', 'success')

        except Exception as e:
            conn.rollback()
            flash(f'Loan application failed: {str(e)}', 'error')

    conn.close()
    return render_template('apply_loan.html', frozen=False)

# ----- VIEW LOAN STATUS -----
@app.route('/customer/loan_status')
@login_required
@role_required('customer')
def loan_status():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT loan_id, loan_type, amount, interest_rate, status, duration_years, paid_status
        FROM loan
        WHERE customer_id = %s
        ORDER BY loan_id DESC
    """, (session['customer_id'],))

    loans = cursor.fetchall()
    conn.close()
    return render_template('loan_status.html', loans=loans)


# ----- TRANSACTION HISTORY -----
# VIVA: Uses JOIN and ORDER BY
# VIVA: Shows most recent transactions first (DESC)
# VIVA: Also shows freeze/unfreeze history from account_freeze_log
@app.route('/customer/history')
@login_required
@role_required('customer')
def transaction_history():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT t.transaction_id, t.date, t.amount, t.transaction_type, t.status, t.account_number
        FROM transaction_record t
        JOIN holds h ON t.account_number = h.account_number
        WHERE h.customer_id = %s
        ORDER BY t.date 
    """, (session['customer_id'],))

    transactions = cursor.fetchall()

    # Get freeze/unfreeze history for customer's accounts
    cursor.execute("""
        SELECT afl.account_number, afl.freeze_reason, 
               afl.frozen_date, afl.unfrozen_date, afl.is_active,
               e.employee_name
        FROM account_freeze_log afl
        JOIN holds h ON afl.account_number = h.account_number
        JOIN employee e ON afl.frozen_by = e.emp_id
        WHERE h.customer_id = %s
        ORDER BY afl.frozen_date DESC
    """, (session['customer_id'],))

    freeze_history = cursor.fetchall()

    # Check if any account is currently frozen
    cursor.execute("""
        SELECT a.account_number, a.status
        FROM account a
        JOIN holds h ON a.account_number = h.account_number
        WHERE h.customer_id = %s AND a.status = 'frozen'
    """, (session['customer_id'],))

    frozen_accounts = cursor.fetchall()

    conn.close()
    return render_template('transaction_history.html',
                           transactions=transactions,
                           freeze_history=freeze_history,
                           frozen_accounts=frozen_accounts)


# =====================================================
#              MANAGER FEATURES
# =====================================================

# ----- MANAGER DASHBOARD -----
@app.route('/manager/dashboard')
@login_required
@role_required('manager')
def manager_dashboard():
    conn = get_db()
    cursor = conn.cursor()

    # Get manager's branch info
    cursor.execute("""
        SELECT e.employee_name, b.branch_name, b.branch_id
        FROM employee e
        JOIN branch b ON e.branch_id = b.branch_id
        WHERE e.emp_id = %s
    """, (session['emp_id'],))

    manager = cursor.fetchone()
    session['branch_id'] = manager['branch_id']

    # Get frozen accounts count for this branch
    cursor.execute("""
        SELECT COUNT(*) as frozen_count
        FROM account
        WHERE branch_id = %s AND status = 'frozen'
    """, (manager['branch_id'],))
    frozen = cursor.fetchone()

    conn.close()
    return render_template('manager_dashboard.html', manager=manager, frozen_count=frozen['frozen_count'])


# ----- VIEW BRANCH CUSTOMERS -----
# VIVA: Manager sees ONLY their branch customers
# VIVA: Uses WHERE branch_id = session branch_id
@app.route('/manager/customers')
@login_required
@role_required('manager')
def view_branch_customers():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT c.customer_id, c.name, c.city, a.account_number, a.balance, a.status, at.type_name
        FROM customer c
        JOIN holds h ON c.customer_id = h.customer_id
        JOIN account a ON h.account_number = a.account_number
        JOIN account_type at ON a.type_id = at.type_id
        WHERE c.branch_id = %s
        ORDER BY c.name
    """, (session['branch_id'],))

    customers = cursor.fetchall()
    conn.close()
    return render_template('manager_customers.html', customers=customers)


# ----- FREEZE ACCOUNT -----
# VIVA: Manager enters reason, system updates account status
# VIVA: Reason is stored and shown to customer when they login
@app.route('/manager/freeze', methods=['GET', 'POST'])
@login_required
@role_required('manager')
def freeze_account():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'POST':
        account_number = int(request.form['account_number'])
        reason = request.form['reason']
        action = request.form['action']

        try:
            if action == 'freeze':
                cursor.execute(
                    "UPDATE account SET status = 'frozen' WHERE account_number = %s",
                    (account_number,)
                )
                cursor.execute("""
                    INSERT INTO account_freeze_log 
                    (account_number, frozen_by, freeze_reason, is_active)
                    VALUES (%s, %s, %s, TRUE)
                """, (account_number, session['emp_id'], reason))

                conn.commit()

                log_activity('FREEZE_ACCOUNT', session['username'], {
                    'account_number': account_number,
                    'reason': reason
                })

                flash(f'Account {account_number} frozen successfully', 'success')

            elif action == 'unfreeze':
                cursor.execute(
                    "UPDATE account SET status = 'active' WHERE account_number = %s",
                    (account_number,)
                )
                cursor.execute("""
                    UPDATE account_freeze_log 
                    SET is_active = FALSE, unfrozen_date = NOW()
                    WHERE account_number = %s AND is_active = TRUE
                """, (account_number,))

                conn.commit()

                log_activity('UNFREEZE_ACCOUNT', session['username'], {
                    'account_number': account_number
                })

                flash(f'Account {account_number} unfrozen successfully', 'success')

        except Exception as e:
            conn.rollback()
            flash(f'Operation failed: {str(e)}', 'error')

    # Get branch accounts for the form
    cursor.execute("""
        SELECT a.account_number, a.balance, a.status, c.name
        FROM account a
        JOIN holds h ON a.account_number = h.account_number
        JOIN customer c ON h.customer_id = c.customer_id
        WHERE a.branch_id = %s
        ORDER BY a.account_number
    """, (session['branch_id'],))
    accounts = cursor.fetchall()

    conn.close()
    return render_template('freeze_account.html', accounts=accounts)


# ----- APPROVE/REJECT LOANS -----
@app.route('/manager/loans', methods=['GET', 'POST'])
@login_required
@role_required('manager')
def manage_loans():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'POST':
        loan_id = int(request.form['loan_id'])
        action = request.form['action']

        try:
            cursor.execute(
                "UPDATE loan SET status = %s WHERE loan_id = %s",
                (action, loan_id)
            )
            conn.commit()
            flash(f'Loan {loan_id} {action} successfully', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Failed: {str(e)}', 'error')

    cursor.execute("""
        SELECT l.loan_id, c.name, l.loan_type, l.amount, l.interest_rate, l.status
        FROM loan l
        JOIN customer c ON l.customer_id = c.customer_id
        WHERE l.branch_id = %s
        ORDER BY l.status, l.loan_id DESC
    """, (session['branch_id'],))

    loans = cursor.fetchall()
    conn.close()
    return render_template('manager_loans.html', loans=loans)


# ----- VIEW BRANCH TRANSACTIONS -----
@app.route('/manager/transactions')
@login_required
@role_required('manager')
def view_branch_transactions():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT t.transaction_id, t.date, t.amount, t.transaction_type, 
               t.status, t.account_number, c.name
        FROM transaction_record t
        JOIN account a ON t.account_number = a.account_number
        JOIN holds h ON a.account_number = h.account_number
        JOIN customer c ON h.customer_id = c.customer_id
        WHERE a.branch_id = %s
        ORDER BY t.date DESC
    """, (session['branch_id'],))

    transactions = cursor.fetchall()
    conn.close()
    return render_template('manager_transactions.html', transactions=transactions)


# ----- BRANCH REPORT -----
# VIVA: Uses aggregate functions SUM, COUNT
# VIVA: Uses GROUP BY
@app.route('/manager/report')
@login_required
@role_required('manager')
def branch_report():
    conn = get_db()
    cursor = conn.cursor()

    # Total customers
    cursor.execute("""
        SELECT COUNT(*) as total_customers
        FROM customer WHERE branch_id = %s
    """, (session['branch_id'],))
    stats = cursor.fetchone()

    # Total deposits
    cursor.execute("""
        SELECT SUM(balance) as total_deposits, COUNT(*) as total_accounts,
               AVG(balance) as avg_balance, MAX(balance) as max_balance, MIN(balance) as min_balance
        FROM account WHERE branch_id = %s
    """, (session['branch_id'],))
    account_stats = cursor.fetchone()

    # Total loans
    cursor.execute("""
        SELECT COUNT(*) as total_loans, SUM(amount) as total_loan_amount
        FROM loan WHERE branch_id = %s AND status = 'approved'
    """, (session['branch_id'],))
    loan_stats = cursor.fetchone()

    # Account type distribution
    cursor.execute("""
        SELECT at.type_name, COUNT(*) as count
        FROM account a
        JOIN account_type at ON a.type_id = at.type_id
        WHERE a.branch_id = %s
        GROUP BY at.type_name
    """, (session['branch_id'],))
    type_dist = cursor.fetchall()

    conn.close()
    return render_template('branch_report.html',
                           stats=stats, account_stats=account_stats,
                           loan_stats=loan_stats, type_dist=type_dist)


# =====================================================
#              ADMIN FEATURES
# =====================================================

# ----- ADMIN DASHBOARD -----
@app.route('/admin/dashboard')
@login_required
@role_required('admin')
def admin_dashboard():
    return render_template('admin_dashboard.html')


# ----- VIEW ALL BRANCHES -----
@app.route('/admin/branches')
@login_required
@role_required('admin')
def view_all_branches():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT b.branch_id, b.branch_name, b.city,
               COUNT(DISTINCT c.customer_id) as customers,
               COUNT(DISTINCT a.account_number) as accounts,
               COALESCE(SUM(a.balance), 0) as total_deposits
        FROM branch b
        LEFT JOIN customer c ON b.branch_id = c.branch_id
        LEFT JOIN account a ON b.branch_id = a.branch_id
        GROUP BY b.branch_id, b.branch_name, b.city
    """)

    branches = cursor.fetchall()
    conn.close()
    return render_template('admin_branches.html', branches=branches)


# ----- VIEW ALL CUSTOMERS (With Branch Filter) -----
@app.route('/admin/customers')
@login_required
@role_required('admin')
def view_all_customers():
    conn = get_db()
    cursor = conn.cursor()

    # Get all branches for dropdown filter
    cursor.execute("SELECT branch_id, branch_name FROM branch ORDER BY branch_name")
    branches = cursor.fetchall()

    # Check if filter is applied
    selected_branch = request.args.get('branch_id', 'all')

    if selected_branch != 'all':
        cursor.execute("""
            SELECT c.customer_id, c.name, c.city, c.date_of_birth, b.branch_name,
                   a.account_number, a.balance, a.status, at.type_name
            FROM customer c
            JOIN branch b ON c.branch_id = b.branch_id
            JOIN holds h ON c.customer_id = h.customer_id
            JOIN account a ON h.account_number = a.account_number
            JOIN account_type at ON a.type_id = at.type_id
            WHERE c.branch_id = %s
            ORDER BY c.name
        """, (selected_branch,))
    else:
        cursor.execute("""
            SELECT c.customer_id, c.name, c.city, c.date_of_birth, b.branch_name,
                   a.account_number, a.balance, a.status, at.type_name
            FROM customer c
            JOIN branch b ON c.branch_id = b.branch_id
            JOIN holds h ON c.customer_id = h.customer_id
            JOIN account a ON h.account_number = a.account_number
            JOIN account_type at ON a.type_id = at.type_id
            ORDER BY b.branch_name, c.name
        """)

    customers = cursor.fetchall()
    conn.close()
    return render_template('admin_customers.html',
                           customers=customers,
                           branches=branches,
                           selected_branch=selected_branch)


# ----- VIEW ALL LOANS -----
@app.route('/admin/loans')
@login_required
@role_required('admin')
def view_all_loans():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT l.loan_id, c.name, l.loan_type, l.amount, 
               l.interest_rate, l.status, b.branch_name
        FROM loan l
        JOIN customer c ON l.customer_id = c.customer_id
        JOIN branch b ON l.branch_id = b.branch_id
        ORDER BY l.status, l.loan_id DESC
    """)

    loans = cursor.fetchall()
    conn.close()
    return render_template('admin_loans.html', loans=loans)


# ----- OVERALL BANK REPORT -----
# VIVA: Aggregate queries across ALL branches
# VIVA: Uses SUM, COUNT, AVG with GROUP BY
@app.route('/admin/report')
@login_required
@role_required('admin')
def overall_report():
    conn = get_db()
    cursor = conn.cursor()

    # Overall stats
    cursor.execute("SELECT COUNT(*) as total FROM customer")
    total_customers = cursor.fetchone()

    cursor.execute("SELECT SUM(balance) as total, AVG(balance) as average FROM account")
    deposits = cursor.fetchone()

    cursor.execute("""
        SELECT COUNT(*) as total, SUM(amount) as total_amount 
        FROM loan WHERE status = 'approved'
    """)
    loans = cursor.fetchone()

    # Per branch breakdown
    cursor.execute("""
        SELECT b.branch_name,
               COUNT(DISTINCT c.customer_id) as customers,
               COALESCE(SUM(a.balance), 0) as deposits,
               (SELECT COUNT(*) FROM loan l WHERE l.branch_id = b.branch_id AND l.status = 'approved') as approved_loans
        FROM branch b
        LEFT JOIN customer c ON b.branch_id = c.branch_id
        LEFT JOIN account a ON b.branch_id = a.branch_id
        GROUP BY b.branch_id, b.branch_name
    """)
    branch_breakdown = cursor.fetchall()

    conn.close()
    return render_template('admin_report.html',
                           total_customers=total_customers,
                           deposits=deposits, loans=loans,
                           branch_breakdown=branch_breakdown)


# =====================================================
#              REGISTRATION (New User)
# =====================================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    conn = get_db()
    cursor = conn.cursor()

    # Get branches for dropdown
    cursor.execute("SELECT branch_id, branch_name, city FROM branch")
    branches = cursor.fetchall()

    if request.method == 'POST':
        name = request.form['name']
        dob = request.form['dob']
        street = request.form['street']
        city = request.form['city']
        state = request.form['state']
        postal_code = request.form['postal_code']
        phone = request.form['phone']
        branch_id = int(request.form['branch_id'])
        account_type = int(request.form['account_type'])
        username = request.form['username']
        password = request.form['password']
        initial_deposit = float(request.form['initial_deposit'])

        # VIVA: Age validation using date of birth
        from datetime import date, datetime
        birth_date = datetime.strptime(dob, '%Y-%m-%d').date()
        today = date.today()
        age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))

        if age < 18:
            flash(f'You must be at least 18 years old to open an account. Your age: {age}', 'error')
            conn.close()
            return render_template('register.html', branches=branches)

        if initial_deposit < 500:
            flash('Minimum initial deposit is ₹500', 'error')
            conn.close()
            return render_template('register.html', branches=branches)

        # Check if username already exists
        cursor.execute("SELECT login_id FROM user_login WHERE username = %s", (username,))
        if cursor.fetchone():
            flash('Username already taken. Choose another.', 'error')
            conn.close()
            return render_template('register.html', branches=branches)

        try:
            # VIVA: Transaction - ALL 5 inserts must succeed or ALL fail
            # Insert 1: Customer
            cursor.execute("""
                INSERT INTO customer (name, street, city, state, postal_code, branch_id, date_of_birth)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (name, street, city, state, postal_code, branch_id, dob))

            customer_id = cursor.lastrowid  # Get the auto-generated customer_id

            # Insert 2: Account
            cursor.execute("""
                INSERT INTO account (balance, branch_id, type_id, status)
                VALUES (%s, %s, %s, 'active')
            """, (initial_deposit, branch_id, account_type))

            account_number = cursor.lastrowid  # Get the auto-generated account_number

            # Insert 3: Holds (link customer to account)
            cursor.execute("""
                INSERT INTO holds (customer_id, account_number)
                VALUES (%s, %s)
            """, (customer_id, account_number))

            # Insert 4: Phone
            cursor.execute("""
                INSERT INTO customer_phone (customer_id, phone_number)
                VALUES (%s, %s)
            """, (customer_id, phone))

            # Insert 5: Login credentials
            cursor.execute("""
                INSERT INTO user_login (username, password_hash, role, customer_id, emp_id)
                VALUES (%s, %s, 'customer', %s, NULL)
            """, (username, password, customer_id))

            # VIVA: Record initial deposit as a transaction
            cursor.execute("""
                INSERT INTO transaction_record (amount, transaction_type, status, account_number)
                VALUES (%s, 'deposit', 'success', %s)
            """, (initial_deposit, account_number))

            conn.commit()
            flash(f'Account created successfully! Your account number is {account_number}. Please login.', 'success')
            conn.close()
            return redirect(url_for('login'))

        except Exception as e:
            conn.rollback()
            flash(f'Registration failed: {str(e)}', 'error')

    conn.close()
    return render_template('register.html', branches=branches)


# =====================================================
#         ADMIN - ADD BRANCH
# =====================================================
@app.route('/admin/add_branch', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def add_branch():
    if request.method == 'POST':
        branch_name = request.form['branch_name']
        city = request.form['city']

        conn = get_db()
        cursor = conn.cursor()

        try:
            cursor.execute(
                "INSERT INTO branch (branch_name, city) VALUES (%s, %s)",
                (branch_name, city)
            )
            conn.commit()
            log_activity('ADD_BRANCH', session['username'], {
                'branch_name': branch_name,
                'city': city
            })
            flash(f'Branch "{branch_name}" in {city} added successfully!', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Failed: {str(e)}', 'error')
        conn.close()

    return render_template('add_branch.html')


# =====================================================
#         ADMIN - ADD MANAGER
# =====================================================
@app.route('/admin/add_manager', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def add_manager():
    conn = get_db()
    cursor = conn.cursor()

    # Get branches for dropdown
    cursor.execute("SELECT branch_id, branch_name, city FROM branch")
    branches = cursor.fetchall()

    # Get branches that already have managers
    cursor.execute("""
        SELECT branch_id FROM employee WHERE designation = 'Manager'
    """)
    managed_branches = [row['branch_id'] for row in cursor.fetchall()]

    if request.method == 'POST':
        emp_name = request.form['emp_name']
        branch_id = int(request.form['branch_id'])
        username = request.form['username']
        password = request.form['password']

        # Check if branch already has a manager
        if branch_id in managed_branches:
            flash('This branch already has a manager!', 'error')
            conn.close()
            return render_template('add_manager.html', branches=branches, managed_branches=managed_branches)

        # Check if username exists
        cursor.execute("SELECT login_id FROM user_login WHERE username = %s", (username,))
        if cursor.fetchone():
            flash('Username already taken', 'error')
            conn.close()
            return render_template('add_manager.html', branches=branches, managed_branches=managed_branches)

        try:
            # Insert employee
            cursor.execute("""
                INSERT INTO employee (employee_name, designation, branch_id)
                VALUES (%s, 'Manager', %s)
            """, (emp_name, branch_id))

            emp_id = cursor.lastrowid

            # Insert login
            cursor.execute("""
                INSERT INTO user_login (username, password_hash, role, customer_id, emp_id)
                VALUES (%s, %s, 'manager', NULL, %s)
            """, (username, password, emp_id))

            conn.commit()
            log_activity('ADD_MANAGER', session['username'], {
                'manager_name': emp_name,
                'branch_id': branch_id,
                'new_username': username
            })
            flash(f'Manager "{emp_name}" added successfully!', 'success')

        except Exception as e:
            conn.rollback()
            flash(f'Failed: {str(e)}', 'error')

    conn.close()
    return render_template('add_manager.html', branches=branches, managed_branches=managed_branches)


# =====================================================
#         MANAGER - CLOSE ACCOUNT
# =====================================================
@app.route('/manager/close_account', methods=['GET', 'POST'])
@login_required
@role_required('manager')
def close_account():
    conn = get_db()
    cursor = conn.cursor()

    # Get branch accounts
    cursor.execute("""
        SELECT a.account_number, a.balance, a.status, c.name
        FROM account a
        JOIN holds h ON a.account_number = h.account_number
        JOIN customer c ON h.customer_id = c.customer_id
        WHERE a.branch_id = %s AND a.status != 'closed'
        ORDER BY a.account_number
    """, (session['branch_id'],))
    accounts = cursor.fetchall()

    if request.method == 'POST':
        account_number = int(request.form['account_number'])

        try:
            # Check balance
            cursor.execute("""
                SELECT balance, status FROM account
                WHERE account_number = %s FOR UPDATE
            """, (account_number,))
            acc = cursor.fetchone()

            if acc['balance'] > 0:
                conn.rollback()
                flash(f'Cannot close account. Balance ₹{acc["balance"]:.2f} must be withdrawn first.', 'error')
                conn.close()
                return render_template('close_account.html', accounts=accounts)

            # Check pending loans
            cursor.execute("""
                SELECT COUNT(*) as pending FROM loan l
                JOIN holds h ON l.customer_id = h.customer_id
                WHERE h.account_number = %s AND l.status = 'pending'
            """, (account_number,))
            loans = cursor.fetchone()

            if loans['pending'] > 0:
                conn.rollback()
                flash('Cannot close account. Customer has pending loan applications.', 'error')
                conn.close()
                return render_template('close_account.html', accounts=accounts)

            # Close the account
            cursor.execute(
                "UPDATE account SET status = 'closed' WHERE account_number = %s",
                (account_number,)
            )

            conn.commit()
            log_activity('CLOSE_ACCOUNT', session['username'], {
                'account_number': account_number
            })
            flash(f'Account {account_number} closed successfully', 'success')

            # Refresh accounts list
            cursor.execute("""
                SELECT a.account_number, a.balance, a.status, c.name
                FROM account a
                JOIN holds h ON a.account_number = h.account_number
                JOIN customer c ON h.customer_id = c.customer_id
                WHERE a.branch_id = %s AND a.status != 'closed'
                ORDER BY a.account_number
            """, (session['branch_id'],))
            accounts = cursor.fetchall()

        except Exception as e:
            conn.rollback()
            flash(f'Failed: {str(e)}', 'error')

    conn.close()
    return render_template('close_account.html', accounts=accounts)


# =====================================================
#         ADMIN - VIEW NoSQL ACTIVITY LOGS
# VIVA: This reads from TinyDB (NoSQL) not MySQL
# VIVA: Shows the difference between SQL and NoSQL
# =====================================================
@app.route('/admin/activity_log')
@login_required
@role_required('admin')
def view_activity_log():
    # VIVA: Reading from NoSQL database (TinyDB)
    # VIVA: No SQL query needed, no JOIN, no table structure
    all_logs = activity_log.all()

    # Sort by timestamp descending (most recent first)
    all_logs.sort(key=lambda x: x.get('timestamp', ''), reverse=True)

    return render_template('activity_log.html', logs=all_logs)


# =====================================================
#         AJAX ENDPOINTS FOR CONCURRENCY DEMO
# VIVA: These return JSON instead of HTML
# VIVA: The frontend JavaScript handles the popup display
# =====================================================

DEMO_MODE = True  # Set to False after viva to remove delay

@app.route('/api/deposit', methods=['POST'])
@login_required
@role_required('customer')
def deposit_ajax():
    import json
    conn = get_db()
    cursor = conn.cursor()

    account_number = int(request.form['account_number'])
    amount = float(request.form['amount'])

    if amount <= 0:
        conn.close()
        return json.dumps({'status': 'error', 'message': 'Amount must be positive'})

    try:
        # VIVA: Lock the row — this is concurrency control
        cursor.execute("""
            SELECT balance, status FROM account
            WHERE account_number = %s FOR UPDATE
        """, (account_number,))
        acc = cursor.fetchone()

        if acc['status'] == 'frozen':
            conn.rollback()
            conn.close()
            return json.dumps({'status': 'error', 'message': 'Account is frozen. Contact branch manager.'})

        # VIVA: Artificial delay to demonstrate locking
        if DEMO_MODE:
            import time
            time.sleep(5)

        cursor.execute("""
            UPDATE account SET balance = balance + %s
            WHERE account_number = %s
        """, (amount, account_number))

        cursor.execute("""
            INSERT INTO transaction_record (amount, transaction_type, status, account_number)
            VALUES (%s, 'deposit', 'success', %s)
        """, (amount, account_number))

        conn.commit()
        log_activity('DEPOSIT', session['username'], {
            'account_number': account_number,
            'amount': amount
        })
        conn.close()
        return json.dumps({'status': 'success', 'message': f'₹{amount:.2f} deposited successfully!'})

    except Exception as e:
        conn.rollback()
        conn.close()
        return json.dumps({'status': 'error', 'message': f'Deposit failed: {str(e)}'})


@app.route('/api/withdraw', methods=['POST'])
@login_required
@role_required('customer')
def withdraw_ajax():
    import json
    conn = get_db()
    cursor = conn.cursor()

    account_number = int(request.form['account_number'])
    amount = float(request.form['amount'])

    if amount <= 0:
        conn.close()
        return json.dumps({'status': 'error', 'message': 'Amount must be positive'})

    try:
        # VIVA: SELECT ... FOR UPDATE locks the row
        cursor.execute("""
            SELECT balance, status FROM account
            WHERE account_number = %s FOR UPDATE
        """, (account_number,))
        acc = cursor.fetchone()

        if acc['status'] == 'frozen':
            conn.rollback()
            conn.close()
            return json.dumps({'status': 'error', 'message': 'Account is frozen. Contact branch manager.'})

        if acc['balance'] < amount:
            conn.rollback()
            conn.close()
            return json.dumps({'status': 'error', 'message': f'Insufficient balance. Available: ₹{acc["balance"]:.2f}'})

        # VIVA: Delay to demonstrate concurrency
        if DEMO_MODE:
            import time
            time.sleep(5)

        cursor.execute("""
            UPDATE account SET balance = balance - %s
            WHERE account_number = %s
        """, (amount, account_number))

        cursor.execute("""
            INSERT INTO transaction_record (amount, transaction_type, status, account_number)
            VALUES (%s, 'withdrawal', 'success', %s)
        """, (amount, account_number))

        conn.commit()
        log_activity('WITHDRAWAL', session['username'], {
            'account_number': account_number,
            'amount': amount
        })
        conn.close()
        return json.dumps({'status': 'success', 'message': f'₹{amount:.2f} withdrawn successfully!'})

    except Exception as e:
        conn.rollback()
        conn.close()
        return json.dumps({'status': 'error', 'message': f'Withdrawal failed: {str(e)}'})


@app.route('/api/transfer', methods=['POST'])
@login_required
@role_required('customer')
def transfer_ajax():
    import json
    conn = get_db()
    cursor = conn.cursor()

    from_account = int(request.form['from_account'])
    to_account = int(request.form['to_account'])
    amount = float(request.form['amount'])

    if amount <= 0:
        conn.close()
        return json.dumps({'status': 'error', 'message': 'Amount must be positive'})

    if from_account == to_account:
        conn.close()
        return json.dumps({'status': 'error', 'message': 'Cannot transfer to same account'})

    try:
        # Check receiver exists
        cursor.execute(
            "SELECT account_number, status FROM account WHERE account_number = %s",
            (to_account,)
        )
        receiver = cursor.fetchone()
        if not receiver:
            conn.close()
            return json.dumps({'status': 'error', 'message': 'Destination account does not exist'})

        # VIVA: Lock ordering prevents deadlock
        first_lock = min(from_account, to_account)
        second_lock = max(from_account, to_account)

        cursor.execute(
            "SELECT balance, status FROM account WHERE account_number = %s FOR UPDATE",
            (first_lock,)
        )
        cursor.execute(
            "SELECT balance, status FROM account WHERE account_number = %s FOR UPDATE",
            (second_lock,)
        )

        # Check sender
        cursor.execute(
            "SELECT balance, status FROM account WHERE account_number = %s",
            (from_account,)
        )
        sender = cursor.fetchone()

        if sender['status'] == 'frozen':
            conn.rollback()
            conn.close()
            return json.dumps({'status': 'error', 'message': 'Your account is frozen. Contact branch manager.'})

        if sender['balance'] < amount:
            conn.rollback()
            conn.close()
            return json.dumps({'status': 'error', 'message': f'Insufficient balance. Available: ₹{sender["balance"]:.2f}'})

        # VIVA: Delay for concurrency demo
        if DEMO_MODE:
            import time
            time.sleep(5)

        cursor.execute(
            "UPDATE account SET balance = balance - %s WHERE account_number = %s",
            (amount, from_account)
        )
        cursor.execute(
            "UPDATE account SET balance = balance + %s WHERE account_number = %s",
            (amount, to_account)
        )
        cursor.execute("""
            INSERT INTO transaction_record (amount, transaction_type, status, account_number)
            VALUES (%s, 'transfer', 'success', %s)
        """, (amount, from_account))

        conn.commit()
        log_activity('TRANSFER', session['username'], {
            'from_account': from_account,
            'to_account': to_account,
            'amount': amount
        })
        conn.close()
        return json.dumps({'status': 'success', 'message': f'₹{amount:.2f} transferred to account {to_account} successfully!'})

    except Exception as e:
        conn.rollback()
        conn.close()
        return json.dumps({'status': 'error', 'message': f'Transfer failed: {str(e)}'})


# =====================================================
#         CUSTOMER - PAY LOAN
# =====================================================
@app.route('/customer/pay_loan/<int:loan_id>', methods=['GET', 'POST'])
@login_required
@role_required('customer')
def pay_loan(loan_id):
    conn = get_db()
    cursor = conn.cursor()

    # Get loan details
    cursor.execute("""
        SELECT loan_id, loan_type, amount, interest_rate, duration_years, status, paid_status, customer_id
        FROM loan
        WHERE loan_id = %s
    """, (loan_id,))
    loan = cursor.fetchone()

    # Validate loan belongs to this customer
    if not loan or loan['customer_id'] != session['customer_id']:
        conn.close()
        flash('Loan not found', 'error')
        return redirect(url_for('loan_status'))

    # Validate loan is approved and unpaid
    if loan['status'] != 'approved' or loan['paid_status'] != 'unpaid':
        conn.close()
        flash('This loan cannot be paid', 'error')
        return redirect(url_for('loan_status'))

    # Calculate total payable using simple interest
    principal = float(loan['amount'])
    rate = float(loan['interest_rate'])
    duration = int(loan['duration_years'])
    interest_amount = (principal * rate * duration) / 100
    total_payable = principal + interest_amount

    # Get customer's accounts for dropdown
    cursor.execute("""
        SELECT a.account_number, a.balance, a.status
        FROM account a
        JOIN holds h ON a.account_number = h.account_number
        WHERE h.customer_id = %s
    """, (session['customer_id'],))
    accounts = cursor.fetchall()

    if request.method == 'POST':
        account_number = int(request.form['account_number'])

        try:
            # Lock the account row
            cursor.execute("""
                SELECT balance, status FROM account
                WHERE account_number = %s FOR UPDATE
            """, (account_number,))
            acc = cursor.fetchone()

            # Check if frozen
            if acc['status'] == 'frozen':
                conn.rollback()
                conn.close()
                flash('This account is frozen. Contact branch manager.', 'error')
                return render_template('pay_loan.html',
                                       loan=loan,
                                       interest_amount=interest_amount,
                                       total_payable=total_payable,
                                       accounts=accounts)

            # Check sufficient balance
            if acc['balance'] < total_payable:
                conn.rollback()
                conn.close()
                flash(f'Insufficient balance. You need ₹{total_payable:.2f} but have ₹{acc["balance"]:.2f}', 'error')
                return render_template('pay_loan.html',
                                       loan=loan,
                                       interest_amount=interest_amount,
                                       total_payable=total_payable,
                                       accounts=accounts)

            # Deduct from account
            cursor.execute("""
                UPDATE account SET balance = balance - %s
                WHERE account_number = %s
            """, (total_payable, account_number))

            # Mark loan as paid
            cursor.execute("""
                UPDATE loan SET paid_status = 'paid'
                WHERE loan_id = %s
            """, (loan_id,))

            # Record transaction
            cursor.execute("""
                INSERT INTO transaction_record (amount, transaction_type, status, account_number)
                VALUES (%s, 'loan_payment', 'success', %s)
            """, (total_payable, account_number))

            conn.commit()
            log_activity('LOAN_PAYMENT', session['username'], {
                'loan_id': loan_id,
                'account_number': account_number,
                'total_paid': total_payable
            })
            flash(f'Loan paid successfully! ₹{total_payable:.2f} deducted from account {account_number}.', 'success')
            conn.close()
            return redirect(url_for('loan_status'))

        except Exception as e:
            conn.rollback()
            flash(f'Payment failed: {str(e)}', 'error')

    conn.close()
    return render_template('pay_loan.html',
                           loan=loan,
                           interest_amount=interest_amount,
                           total_payable=total_payable,
                           accounts=accounts)

# =====================================================
# RUN THE APPLICATION
# VIVA: debug=True shows errors in browser (development only)
# VIVA: In production, debug=False
if __name__ == '__main__':
    app.run(debug=True, port=5000, threaded=True)# =====================================================
