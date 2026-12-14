import streamlit as st
import psycopg2

st.set_page_config(page_title="Online Auction System", layout="wide")

# ---------------- DB STUFF

def get_connection():
    return psycopg2.connect(
        database="auction_project",
        user="danny",   
        password="",
        host="localhost",
        port="5432"
    )

def run_select(query, params=None):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

def run_change(query, params=None):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query, params)
    conn.commit()
    cur.close()
    conn.close()

def next_id(table, col):
    rows = run_select(f"SELECT COALESCE(MAX({col}), 0) + 1 FROM {table}")
    return rows[0][0]

# - ACCOUNT 

def login_user(login, password):
    rows = run_select(
        "SELECT login, role FROM users WHERE login = %s AND password = %s",
        (login, password)
    )
    if rows:
        return rows[0]
    return None

def create_account(login, password, phone, address):
    run_change("""
        INSERT INTO users(login, password, phone_num, address, role)
        VALUES (%s, %s, %s, %s, 'Buyer')
    """, (login, password, phone, address))

# - AUCTIONS

def get_active_auctions():
    return run_select("""
        SELECT auction.auction_id, item.item_name, item.category,
               item.starting_price, item.item_condition, item.description,
               auction.current_highest_bid, auction.seller_login
        FROM auction
        JOIN item ON auction.item_id = item.item_id
        WHERE auction.auction_status = 'Active'
        ORDER BY auction.auction_id
    """)

def search_auctions(category, max_price):
    query = """
        SELECT auction.auction_id, item.item_name, item.category,
               item.starting_price, item.item_condition, item.description,
               auction.current_highest_bid, auction.seller_login
        FROM auction
        JOIN item ON auction.item_id = item.item_id
        WHERE auction.auction_status = 'Active'
    """
    params = []

    if category:
        query += " AND item.category ILIKE %s"
        params.append("%" + category + "%")

    if max_price:
        query += " AND auction.current_highest_bid <= %s"
        params.append(max_price)

    query += " ORDER BY auction.auction_id"
    return run_select(query, tuple(params))

def place_bid(auction_id, buyer_login, bid_amount):
    rows = run_select("""
        SELECT current_highest_bid, seller_login
        FROM auction
        WHERE auction_id = %s AND auction_status = 'Active'
    """, (auction_id,))

    if not rows:
        return False, "Auction not found or not active."

    current_bid = rows[0][0]
    seller_login = rows[0][1]

    if buyer_login == seller_login:
        return False, "You cannot bid on your own auction."

    if bid_amount <= current_bid:
        return False, "Bid must be higher than the current bid."

    bid_id = next_id("bid", "bid_id")

    run_change("""
        INSERT INTO bid(bid_id, auction_id, buyer_login, bid_amount)
        VALUES (%s, %s, %s, %s)
    """, (bid_id, auction_id, buyer_login, bid_amount))

    run_change("""
        UPDATE auction
        SET current_highest_bid = %s, winner_login = %s
        WHERE auction_id = %s
    """, (bid_amount, buyer_login, auction_id))

    return True, "Bid placed successfully."

def create_auction(seller_login, item_name, category, description, condition, starting_price, image_url):
    item_id = next_id("item", "item_id")
    auction_id = next_id("auction", "auction_id")

    if image_url == "":
        image_url = None

    run_change("""
        INSERT INTO item(item_id, item_name, category, starting_price,
                         image_url, item_condition, description, seller_login)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (item_id, item_name, category, starting_price, image_url, condition, description, seller_login))

    run_change("""
        INSERT INTO auction(auction_id, item_id, seller_login, current_highest_bid)
        VALUES (%s, %s, %s, %s)
    """, (auction_id, item_id, seller_login, starting_price))

    return auction_id

def get_seller_auctions(seller_login):
    return run_select("""
        SELECT auction.auction_id, item.item_name, auction.current_highest_bid,
               auction.auction_status, auction.winner_login
        FROM auction
        JOIN item ON auction.item_id = item.item_id
        WHERE auction.seller_login = %s
        ORDER BY auction.auction_id
    """, (seller_login,))

def end_auction(auction_id, seller_login):
    rows = run_select("""
        SELECT winner_login, current_highest_bid
        FROM auction
        WHERE auction_id = %s AND seller_login = %s
    """, (auction_id, seller_login))

    if not rows:
        return False, "Auction not found."

    winner = rows[0][0]
    amount = rows[0][1]

    run_change("""
        UPDATE auction
        SET auction_status = 'Closed'
        WHERE auction_id = %s AND seller_login = %s
    """, (auction_id, seller_login))

    if winner:
        payment_id = next_id("payment", "payment_id")
        run_change("""
            INSERT INTO payment(payment_id, auction_id, buyer_login, amount)
            VALUES (%s, %s, %s, %s)
        """, (payment_id, auction_id, winner, amount))

    return True, "Auction closed."

# - BUYER STUFF

def get_my_bids(login):
    return run_select("""
        SELECT item.item_name, auction.auction_id, auction.current_highest_bid,
               auction.auction_status, auction.winner_login
        FROM auction
        JOIN item ON auction.item_id = item.item_id
        WHERE auction.auction_id IN (
            SELECT auction_id FROM bid WHERE buyer_login = %s
        )
        ORDER BY auction.auction_id
    """, (login,))

def get_pending_payments(login):
    return run_select("""
        SELECT payment.payment_id, item.item_name, payment.amount, payment.auction_id
        FROM payment
        JOIN auction ON payment.auction_id = auction.auction_id
        JOIN item ON auction.item_id = item.item_id
        WHERE payment.buyer_login = %s AND payment.payment_status = 'Pending'
    """, (login,))

def make_payment(payment_id, login):
    rows = run_select("""
        SELECT auction_id, amount
        FROM payment
        WHERE payment_id = %s AND buyer_login = %s AND payment_status = 'Pending'
    """, (payment_id, login))

    if not rows:
        return False, "Payment not found."

    auction_id = rows[0][0]

    run_change("UPDATE payment SET payment_status = 'Completed' WHERE payment_id = %s", (payment_id,))

    address = run_select("SELECT address FROM users WHERE login = %s", (login,))[0][0]
    shipment_id = next_id("shipment", "shipment_id")

    run_change("""
        INSERT INTO shipment(shipment_id, auction_id, address)
        VALUES (%s, %s, %s)
    """, (shipment_id, auction_id, address))

    return True, "Payment completed and shipment created."

def get_shipments(login):
    return run_select("""
        SELECT shipment.shipment_id, item.item_name, shipment.address,
               shipment.shipment_status, shipment.tracking_number
        FROM shipment
        JOIN auction ON shipment.auction_id = auction.auction_id
        JOIN item ON auction.item_id = item.item_id
        WHERE auction.winner_login = %s
    """, (login,))

# - ADMIN

def get_users():
    return run_select("SELECT login, role, phone_num, address FROM users ORDER BY login")

def change_role(login, role):
    run_change("UPDATE users SET role = %s WHERE login = %s", (role, login))

def get_all_auctions():
    return run_select("""
        SELECT auction.auction_id, item.item_name, auction.seller_login,
               auction.current_highest_bid, auction.auction_status, auction.winner_login
        FROM auction
        JOIN item ON auction.item_id = item.item_id
        ORDER BY auction.auction_id
    """)

def get_all_items():
    return run_select("""
        SELECT item_id, item_name, category, starting_price, seller_login, item_condition
        FROM item
        ORDER BY item_id
    """)

def get_all_shipments():
    return run_select("""
        SELECT shipment.shipment_id, item.item_name, shipment.address,
               shipment.shipment_status, shipment.tracking_number
        FROM shipment
        JOIN auction ON shipment.auction_id = auction.auction_id
        JOIN item ON auction.item_id = item.item_id
        ORDER BY shipment.shipment_id
    """)

def update_shipment(shipment_id, status, tracking):
    run_change("""
        UPDATE shipment
        SET shipment_status = %s, tracking_number = %s
        WHERE shipment_id = %s
    """, (status, tracking, shipment_id))

# - UI STYLE

st.markdown("""
<style>
.stApp {
    background-color: #f4f8ff;
    color: black;
            
}
.big-title {
    color: #003DA5;
    font-size: 42px;
    font-weight: 800;
}
.card {
    background-color: white;
    padding: 22px;
    border-radius: 16px;
    border-left: 7px solid #B3A369;
    box-shadow: 0px 3px 12px rgba(0,0,0,0.10);
    margin-bottom: 18px;
    color: #1f1f1f;
}
            

.card h3 {
    color: #003DA5;
}

.card p {
    color: #1f1f1f;
}
            
.price {
    color: #003DA5;
    font-size: 24px;
    font-weight: 700;
}
.small {
    color: #555;
}
</style>
""", unsafe_allow_html=True)

if "login" not in st.session_state:
    st.session_state["login"] = None

if "role" not in st.session_state:
    st.session_state["role"] = None

# -SIDEBAR

st.sidebar.title("Auction System")

if st.session_state["login"]:
    st.sidebar.success("Logged in as " + st.session_state["login"])
    st.sidebar.write("Role:", st.session_state["role"])

    if st.sidebar.button("Logout"):
        st.session_state["login"] = None
        st.session_state["role"] = None
        st.rerun()

menu = st.sidebar.selectbox(
    "Menu",
    ["Home", "Login", "Create Account", "Browse Auctions",
     "Buyer Dashboard", "Seller Dashboard", "Admin Dashboard"]
)

# - HOME 

if menu == "Home":
    st.markdown('<div class="big-title">Online Auction and Bidding System</div>', unsafe_allow_html=True)
    st.write("UCR Student marketplace for buyers, sellers, and admins.")
    st.write("THis UI connects to the PostgreSQL backend.")

# - LOGIN 

elif menu == "Login":
    st.header("Login")

    login = st.text_input("Username")
    password = st.text_input("Password", type="password")

    if st.button("Login"):
        user = login_user(login, password)

        if user:
            st.session_state["login"] = user[0]
            st.session_state["role"] = user[1]
            st.success("Login successful.")
            st.rerun()
        else:
            st.error("Invalid username or password.")

# - CREATE ACCOUNT

elif menu == "Create Account":
    st.header("Create Account")

    login = st.text_input("Choose username")
    password = st.text_input("Choose password", type="password")
    phone = st.text_input("Phone number")
    address = st.text_input("Address")

    if st.button("Create Account"):
        try:
            create_account(login, password, phone, address)
            st.success("Account created. New users are Buyers by default.")
        except Exception as e:
            st.error(e)

# - BROWSE

elif menu == "Browse Auctions":
    st.header("Browse Auctions")

    col1, col2 = st.columns(2)
    with col1:
        category = st.text_input("Search category")
    with col2:
        max_price = st.number_input("Max price", min_value=0.0, step=1.0)

    if category or max_price > 0:
        auctions = search_auctions(category, max_price)
    else:
        auctions = get_active_auctions()

    if not auctions:
        st.info("No active auctions found.")
    else:
        for a in auctions:
            st.markdown(f"""
            <div class="card">
                <h3>{a[1]}</h3>
                <p class="small">Auction ID: {a[0]} | Category: {a[2]} | Seller: {a[7]}</p>
                <p>{a[5]}</p>
                <p>Condition: {a[4]}</p>
                <p>Starting Price: ${a[3]}</p>
                <p class="price">Current Bid: ${a[6]}</p>
            </div>
            """, unsafe_allow_html=True)

# - BUYER DASHBOARD

elif menu == "Buyer Dashboard":
    st.header("Buyer Dashboard")

    if not st.session_state["login"]:
        st.warning("Please login first.")
    else:
        st.subheader("Place Bid")
        auction_id = st.number_input("Auction ID", min_value=1, step=1)
        bid_amount = st.number_input("Bid Amount", min_value=0.0, step=1.0)

        if st.button("Submit Bid"):
            ok, msg = place_bid(auction_id, st.session_state["login"], bid_amount)
            if ok:
                st.success(msg)
            else:
                st.error(msg)

        st.divider()

        st.subheader("My Auction Status")
        bids = get_my_bids(st.session_state["login"])

        if not bids:
            st.info("You have not bid on any auctions.")
        else:
            for b in bids:
                st.write(b)

        st.divider()

        st.subheader("Pending Payments")
        payments = get_pending_payments(st.session_state["login"])

        if not payments:
            st.info("No pending payments.")
        else:
            for p in payments:
                st.write(f"Payment ID: {p[0]} | Item: {p[1]} | Amount: ${p[2]}")
            
            pay_id = st.number_input("Payment ID to pay", min_value=1, step=1)
            if st.button("Make Payment"):
                ok, msg = make_payment(pay_id, st.session_state["login"])
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

        st.divider()

        st.subheader("Shipments")
        shipments = get_shipments(st.session_state["login"])

        if not shipments:
            st.info("No shipments.")
        else:
            for s in shipments:
                st.write(s)

# - SELLER DASHBOARD

elif menu == "Seller Dashboard":
    st.header("Seller Dashboard")

    if not st.session_state["login"]:
        st.warning("Please login first.")
    elif st.session_state["role"] not in ["Seller", "Admin"]:
        st.error("Only Sellers or Admins can use this page.")
    else:
        st.subheader("Create Auction")

        item_name = st.text_input("Item Name")
        category = st.text_input("Category")
        description = st.text_area("Description")
        condition = st.text_input("Condition")
        starting_price = st.number_input("Starting Price", min_value=0.0, step=1.0)
        image_url = st.text_input("Image URL optional")

        if st.button("Create Auction"):
            auction_id = create_auction(
                st.session_state["login"],
                item_name,
                category,
                description,
                condition,
                starting_price,
                image_url
            )
            st.success("Auction created. Auction ID: " + str(auction_id))

        st.divider()

        st.subheader("My Auctions")
        auctions = get_seller_auctions(st.session_state["login"])

        if not auctions:
            st.info("No auctions found.")
        else:
            for a in auctions:
                st.write(f"ID: {a[0]} | Item: {a[1]} | Bid: ${a[2]} | Status: {a[3]} | Winner: {a[4]}")

            close_id = st.number_input("Auction ID to close", min_value=1, step=1)

            if st.button("End Auction"):
                ok, msg = end_auction(close_id, st.session_state["login"])
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

# - ADMIN DASHBOARD 

elif menu == "Admin Dashboard":
    st.header("Admin Dashboard")

    if not st.session_state["login"]:
        st.warning("Please login first.")
    elif st.session_state["role"] != "Admin":
        st.error("Only Admins can use this page.")
    else:
        st.subheader("Users")
        users = get_users()
        for u in users:
            st.write(f"Login: {u[0]} | Role: {u[1]} | Phone: {u[2]} | Address: {u[3]}")

        st.write("Change User Role")
        user_to_change = st.text_input("Username to update")
        new_role = st.selectbox("New role", ["Buyer", "Seller", "Admin"])

        if st.button("Update Role"):
            change_role(user_to_change, new_role)
            st.success("Role updated.")

        st.divider()

        st.subheader("All Auctions")
        auctions = get_all_auctions()
        for a in auctions:
            st.write(a)

        st.divider()

        st.subheader("All Items")
        items = get_all_items()
        for i in items:
            st.write(i)

        st.divider()

        st.subheader("Shipments")
        shipments = get_all_shipments()
        for s in shipments:
            st.write(s)

        shipment_id = st.number_input("Shipment ID to update", min_value=1, step=1)
        status = st.selectbox("Shipment status", ["Pending", "Shipped", "Delivered"])
        tracking = st.text_input("Tracking number")

        if st.button("Update Shipment"):
            update_shipment(shipment_id, status, tracking)
            st.success("Shipment updated.")