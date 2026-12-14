import sys
from db import EmbeddedSQL
def greeting():
    print("\n\n*******************************************************")
    print("              Auction Login                          ")
    print("*******************************************************\n")


def read_choice():
    """
    Reads the user's menu choice from the keyboard.
    Keeps prompting until a valid integer is entered.
    """
    while True:
        try:
            return int(input("User choice: "))
        except ValueError:
            print("Your input is invalid!")



# QUERIES
def query_login(esql):
    cursor = esql._connection.cursor()
    username = input("Username: ")
    password = input("Password: ")
    cursor.execute("SELECT login, role FROM users WHERE login = %s AND password = %s", (username, password))
    row = cursor.fetchone()
    if row:
        print(f"Welcome back, {row[1]} {row[0]}!")
        return row
    else:
        print("Invalid login credentials.")
        return None

def query_register(esql):
    cursor = esql._connection.cursor()
    while True:
        username = input("Enter username you want to use: ")
        cursor.execute("SELECT login FROM users WHERE login = %s", (username,))
        if cursor.fetchone():
            print("Username already taken. Please try another.")
        else:
            break
    while True:
        password = input("Enter password you want to use: ")
        confirm = input("Confirm your password: ")
        if (password == confirm):
            break
        print("Passwords do not match. Try again.")
    phone = input("Enter the phone number you wish to use: ")
    while True:
        address1 = input("Enter your street address: ")
        address2 = input("Enter your city: ")
        address3 = input("Enter your state: ")
        address4 = input("Enter your zipcode: ")
        address = address1 + " " + address2 + ", " + address3 + " " + address4
        print(f"Your inputted address is: {address}")
        confirmAddress = input("Is this correct? (Y/N): ")
        if confirmAddress.lower() == 'y':
            break
        print("Please try again.")
    role = 'Buyer'
    cursor.execute("INSERT INTO users (login, password, phone_num, address, role) VALUES (%s, %s, %s, %s, %s)", (username, password, phone, address, role))
    esql._connection.commit()
    print("Account successfully made! You are automatically a buyer by default.")

def query_reset(esql):
    cursor = esql._connection.cursor()
    username = input("Enter your username: ")
    cursor.execute("SELECT login FROM users WHERE login = %s", (username,))
    row = cursor.fetchone()
    
    if not row:
        print("Username not found.")
        return

    
    while True:
        new_password = input("Enter new password: ")
        confirm = input("Confirm new password: ")
        if new_password == confirm:
            break
        print("Passwords do not match. Try again.")

    cursor.execute("UPDATE users SET password = %s WHERE login = %s",(new_password, username))

    esql._connection.commit()
    cursor.close()


def browse_items(esql):
    cursor = esql._connection.cursor()
    cursor.execute("SELECT Item.item_name, Item.category, Item.starting_price, Item.item_condition, Auction.current_highest_bid, Auction.auction_status FROM item Item JOIN auction Auction ON Item.item_id = Auction.item_id WHERE Auction.auction_status = 'Active'")
    rows = cursor.fetchall()
    for row in rows:
        print(f"Item: {row[0]} | Category: {row[1]} | Starting Price: ${row[2]} | Condition: {row[3]} | Current Bid: ${row[4]}")
    cursor.close()

def search_auctions(esql):
    cursor = esql._connection.cursor()
    category = input("Which category of items are you looking for? (press enter to skip) ")
    while True:
        price = input("Highest price you're looking for? (press Enter to skip) ")
        if not price:
            break
        try:
            price = float(price)
            if price >= 0:
                break
            print("Price must be a positive number.")
        except ValueError:
            print("Invalid input. Please enter a valid number.")

    query = "SELECT Item.item_name, Item.category, Item.starting_price, Item.item_condition, Auction.current_highest_bid, Auction.auction_status FROM item Item JOIN auction Auction ON Item.item_id = Auction.item_id WHERE Auction.auction_status = 'Active'"
    parameters = []
    if category:
        query += " AND Item.category = %s"
        parameters.append(category)
    if price:
        query += " AND Auction.current_highest_bid <= %s"
        parameters.append(price)
    cursor.execute(query, parameters)
    rows = cursor.fetchall()
    for row in rows:
        print(f"Item: {row[0]} | Category: {row[1]} | Starting Price: ${row[2]} | Condition: ${row[3]} | Current Bid: ${row[4]}")
    cursor.close()

def place_bid(esql, username):
    cursor = esql._connection.cursor()

    cursor.execute("SELECT Auction.auction_id, Auction.current_highest_bid, Auction.auction_status, Item.item_name, Item.category, Auction.seller_login FROM auction Auction JOIN item Item ON Auction.item_id = Item.item_id WHERE Auction.auction_status = 'Active'")

    rows = cursor.fetchall()
    
    if not rows:
        print("Sorry, there are currently no auctions ongoing at the moment.")
        cursor.close()
        return
    
    for row in rows:
        print(f"Auction ID: {row[0]} | Item: {row[3]} | Category: {row[4]} | Current Bid: ${row[1]}")
    
    auction_id = input("\nEnter auction ID to bid on: ")

    cursor.execute("SELECT Auction.auction_id, Auction.auction_status, Auction.current_highest_bid, Auction.seller_login FROM auction Auction WHERE auction_id = %s AND Auction.auction_status = 'Active'", (auction_id,))

    auction = cursor.fetchone()

    if not auction:
        print("Auction does not exist.")
        cursor.close()
        return

    current_highest_bid = auction[2]
    seller_username = auction[3]

    if (seller_username == username):
        print("Cannot bid on your own auction.")
        cursor.close()
        return
    print(f"Current highest bid: ${current_highest_bid}")

    while True:
        try:
            bid = float(input("Enter your bid amount: $"))
            if bid > current_highest_bid:
                break
            print(f"Bid must be higher than current bid of ${current_highest_bid}.")
        except ValueError:
            print("Invalid input. Please enter a valid number.")
    
    cursor.execute("SELECT COALESCE(MAX(bid_id), 0) FROM bid")
    new_bid_id = cursor.fetchone()[0] + 1

    cursor.execute("INSERT INTO bid (bid_id, auction_id, buyer_login, bid_amount) VALUES (%s, %s, %s, %s)", (new_bid_id, auction_id, username, bid))
    cursor.execute("UPDATE auction SET current_highest_bid = %s, winner_login = %s WHERE auction_id = %s", (bid, username, auction_id))

    esql._connection.commit()
    print(f"Bid of ${bid} placed successfully!")
    cursor.close()

def view_auction_status(esql, username):
    cursor = esql._connection.cursor()
    
    cursor.execute("SELECT Item.item_name, Auction.auction_id, Auction.current_highest_bid, Auction.auction_status, Auction.winner_login FROM auction Auction JOIN item Item ON Auction.item_id = Item.item_id WHERE Auction.auction_id IN (SELECT DISTINCT auction_id FROM bid WHERE buyer_login = %s)", (username,))
    
    rows = cursor.fetchall()
    
    if not rows:
        print("You have not bid on any auctions.")
        cursor.close()
        return
    
    for row in rows:
        print(f"\nItem: {row[0]} | Auction ID: {row[1]} | Current Bid: ${row[2]} | Status: {row[3]}")
        if row[3] == 'Closed':
            if row[4] == username:
                print("  >> You WON this auction!")
            else:
                print(f"  >> You lost. Winner: {row[4]}")
    
    cursor.close()

def modify_profile(esql, username):
    cursor = esql._connection.cursor()
    print("Do you want to modify phone number, password, or address?")
    print("P. phone number")
    print("Q. password")
    print("A. address")
    choice = input("Enter choice: ").upper()

    if choice == 'P':
        phone_num = input("Enter new phone number: ")
        cursor.execute("UPDATE users SET phone_num = %s WHERE login = %s", (phone_num, username))
        esql._connection.commit()
    elif choice == 'Q':
        while True:
            password = input("Enter password you want to use: ")
            confirm = input("Confirm your password: ")
            if (password == confirm):
                break
            print("Passwords do not match. Try again.")
        cursor.execute("UPDATE users SET password = %s WHERE login = %s", (password, username))
        esql._connection.commit()
    elif choice == 'A':
        while True:
            address1 = input("Enter your street address: ")
            address2 = input("Enter your city: ")
            address3 = input("Enter your state: ")
            address4 = input("Enter your zipcode: ")
            address = address1 + " " + address2 + ", " + address3 + " " + address4
            print(f"Your inputted address is: {address}")
            confirmAddress = input("Is this correct? (Y/N): ")
            if confirmAddress.lower() == 'y':
                break
            print("Please try again.")
        cursor.execute("UPDATE users SET address = %s WHERE login = %s", (address, username))
        esql._connection.commit()
    else:
        print("Invalid choice.")

def buyer_payment(esql, username):
    cursor = esql._connection.cursor()
    cursor.execute("SELECT Payment.payment_id, Item.item_name, Payment.amount FROM payment Payment JOIN auction Auction ON Auction.auction_id = Payment.auction_id JOIN item Item on Auction.item_id = Item.item_id WHERE Payment.buyer_login = %s AND Payment.payment_status = 'Pending'", (username,))

    rows = cursor.fetchall()

    if not rows:
        print("You don't have any pending payments.")
        cursor.close()
        return
    
    for row in rows:
        print(f"Payment ID: {row[0]} | Item: {row[1]} | Money owed: ${row[2]}")
    
    payment_id = input("Enter payment ID to pay: ")
    cursor.execute("SELECT payment_id, auction_id, amount FROM payment WHERE payment_id = %s AND buyer_login = %s", (payment_id, username))
    payment = cursor.fetchone()

    if not payment:
        print("Payment ID is invalid or you don't own this payment.")
        cursor.close()
        return

    cursor.execute("UPDATE payment SET payment_status = 'Completed' WHERE payment_id = %s", (payment_id,))
    esql._connection.commit()

    auction_id = payment[1]

    cursor.execute("SELECT address FROM users WHERE login = %s", (username,))
    address = cursor.fetchone()[0]

    cursor.execute("SELECT COALESCE(MAX(shipment_id), 0) FROM shipment")
    new_shipment_id = cursor.fetchone()[0] + 1

    cursor.execute("INSERT INTO shipment (shipment_id, auction_id, address) VALUES (%s, %s, %s)", (new_shipment_id, auction_id, address))
    esql._connection.commit()

    print(f"Payment of ${payment[2]} completed! Shipment created.")
    cursor.close()


def view_shipments(esql, username):
    cursor = esql._connection.cursor()
    cursor.execute("SELECT Shipment.shipment_id, Item.item_name, Shipment.address, Shipment.shipment_status, Shipment.tracking_number FROM shipment Shipment JOIN auction Auction on Shipment.auction_id = Auction.auction_id JOIN item Item on Auction.item_id = Item.item_id WHERE Auction.winner_login = %s", (username,))
    rows = cursor.fetchall()

    if not rows:
        print("You have no shipments currently.")
        cursor.close()
        return
    
    for row in rows:
        print(f"Shipment ID: {row[0]} | Item: {row[1]} | Address: {row[2]} | Status: {row[3]} | Tracking number: {row[4]}")
    cursor.close()


def buyer(esql, user):
    username = user[0]
    role = user[1]
    while True:
        print("BUYER MENU")
        print("---------")
        print("1. Browse items")
        print("2. Search auctions")
        print("3. Place bid")
        print("4. View auction status")
        print("5. View/Edit profile")
        print("6. Make payment")
        print("7. View shipments")
        print("8. Logout")

        choice = read_choice()

        if choice == 1: browse_items(esql)
        elif choice == 2: search_auctions(esql)
        elif choice == 3: place_bid(esql, username)
        elif choice == 4: view_auction_status(esql, username)
        elif choice == 5: modify_profile(esql, username)
        elif choice == 6: buyer_payment(esql, username)
        elif choice == 7: view_shipments(esql, username)
        elif choice == 8: break
        else: print("Unrecognized choice!")

def create_auction(esql, username):
    cursor = esql._connection.cursor()
    item_name = input("Enter item name: ")
    category = input("Enter category: ")
    description = input("Enter description: ")
    condition = input("Enter item condition: ")

    while True:
        try:
            starting_price = float(input("Enter starting price: $"))
            if starting_price >= 0:
                break
            print("Price must be positive.")
        except ValueError:
            print("Please enter a valid number.")
    
    image_url = input("Enter image URL. If you don't want to include an image URL just press Enter to skip: ")
    if not image_url:
        image_url = None
    
    cursor.execute("SELECT COALESCE(MAX(item_id), 0) FROM item")
    new_item_id = cursor.fetchone()[0] + 1
    
    cursor.execute("SELECT COALESCE(MAX(auction_id), 0) FROM auction")
    new_auction_id = cursor.fetchone()[0] + 1

    cursor.execute("INSERT INTO item (item_id, item_name, category, starting_price, image_url, item_condition, description, seller_login) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", (new_item_id, item_name, category, starting_price, image_url, condition, description, username))
    cursor.execute("INSERT INTO auction (auction_id, item_id, seller_login, current_highest_bid) VALUES (%s, %s, %s, %s)", (new_auction_id, new_item_id, username, starting_price))

    esql._connection.commit()
    print(f"Auction created successfully! Auction ID: {new_auction_id}")
    cursor.close()

def manage_auction(esql, username):
    cursor = esql._connection.cursor()
    cursor.execute("SELECT Auction.auction_id, Item.item_name, Auction.current_highest_bid, Auction.auction_status FROM auction Auction JOIN item Item ON Auction.item_id = Item.item_id WHERE Auction.seller_login = %s", (username,))


    rows = cursor.fetchall()
    if not rows:
        print("You have no auctions.")
        cursor.close()
        return
    
    for row in rows:
        print(f"ID: {row[0]} | Item: {row[1]} | Current Bid: ${row[2]} | Status: {row[3]}")
    
    
    auction_id = input("Enter the auctionID you want to modify: ")

    cursor.execute("SELECT auction_id FROM auction WHERE auction_id = %s AND seller_login = %s", (auction_id, username))
    if not cursor.fetchone():
        print("Invalid auction ID.")
        cursor.close()
        return
    print("1. End auction")
    print("2. Update item info")
    choice = read_choice()

    if choice == 1:

        cursor.execute("UPDATE auction SET auction_status = 'Closed' WHERE auction_id = %s AND seller_login = %s", (auction_id, username))
        esql._connection.commit()

        cursor.execute("SELECT winner_login, current_highest_bid FROM auction WHERE auction_id = %s", (auction_id,))
        row2 = cursor.fetchone()

        if not row2 or not row2[0]:
            print("This auction has no winner.")
        else:
            winner_login = row2[0]
            payment = row2[1]
            cursor.execute("SELECT COALESCE(MAX(payment_id), 0) FROM payment")
            new_payment_id = cursor.fetchone()[0] + 1
            cursor.execute("INSERT INTO payment (payment_id, auction_id, buyer_login, amount) VALUES (%s, %s, %s, %s)", (new_payment_id, auction_id, winner_login, payment))
            esql._connection.commit()
            print(f"Auction closed successfully. The winner is {winner_login} with a bid of ${payment}!")
    elif choice == 2:
        print("What would you like to update?")
        print("1. Item name")
        print("2. Description")
        print("3. Item condition")
        print("4. Image URL")
        choice = read_choice()

        if choice == 1:
            item_name = input("Enter new item name: ")
            cursor.execute(f"UPDATE item SET item_name = %s WHERE item_id = (SELECT item_id FROM auction WHERE auction_id = %s) AND seller_login = %s", (item_name, auction_id, username))
            esql._connection.commit()
        elif choice == 2:
            description = input("Enter new description: ")
            cursor.execute(f"UPDATE item SET description = %s WHERE item_id = (SELECT item_id FROM auction WHERE auction_id = %s) AND seller_login = %s", (description, auction_id, username))
            esql._connection.commit()
        elif choice == 3:
            condition = input("Enter new condition: ")
            cursor.execute(f"UPDATE item SET item_condition = %s WHERE item_id = (SELECT item_id FROM auction WHERE auction_id = %s) AND seller_login = %s", (condition, auction_id, username))
            esql._connection.commit()
        elif choice == 4:
            image_url = input("Enter new image URL: ")
            cursor.execute(f"UPDATE item SET image_url = %s WHERE item_id = (SELECT item_id FROM auction WHERE auction_id = %s) AND seller_login = %s", (image_url, auction_id, username))
            esql._connection.commit()
        else:
            print("Invalid choice.")
            return
        print("Item updated successfully.")






def seller(esql, user):
    username = user[0]
    role = user[1]
    while True:
        print("SELLER MENU")
        print("---------")
        print("1. Browse items")
        print("2. Search auctions")
        print("3. Place bid")
        print("4. View auction status")
        print("5. View/Edit profile")
        print("6. Create auction")
        print("7. Manage auction")
        print("8. Logout")

        choice = read_choice()

        if choice == 1: browse_items(esql)
        elif choice == 2: search_auctions(esql)
        elif choice == 3: place_bid(esql, username)
        elif choice == 4: view_auction_status(esql, username)
        elif choice == 5: modify_profile(esql, username)
        elif choice == 6: create_auction(esql, username)
        elif choice == 7: manage_auction(esql, username)
        elif choice == 8: break
        else: print("Unrecognized choice!")


def manage_users(esql):
    cursor = esql._connection.cursor()
    cursor.execute("SELECT login, role, phone_num, address FROM users")
    rows = cursor.fetchall()
    for row in rows:
        print(f"Login: {row[0]} | Role: {row[1]} | Phone: {row[2]} | Address: {row[3]}")
    
    username = input("\nEnter username to manage: ")
    cursor.execute("SELECT login FROM users WHERE login = %s", (username,))
    if not cursor.fetchone():
        print("User not found.")
        cursor.close()
        return

    print("1. Change role to Buyer")
    print("2. Change role to Seller")
    print("3. Change role to Admin")
    choice = read_choice()

    if choice == 1: new_role = 'Buyer'
    elif choice == 2: new_role = 'Seller'
    elif choice == 3: new_role = 'Admin'
    else:
        print("Invalid choice.")
        cursor.close()
        return

    cursor.execute("UPDATE users SET role = %s WHERE login = %s", (new_role, username))
    esql._connection.commit()
    print(f"Role updated to {new_role}.")
    cursor.close()

def monitor_auctions(esql):
    cursor = esql._connection.cursor()
    cursor.execute("SELECT Auction.auction_id, Item.item_name, Auction.seller_login, Auction.current_highest_bid, Auction.auction_status, Auction.winner_login FROM auction Auction JOIN item Item ON Auction.item_id = Item.item_id")
    rows = cursor.fetchall()
    if not rows:
        print("No auctions found.")
        cursor.close()
        return
    for row in rows:
        print(f"ID: {row[0]} | Item: {row[1]} | Seller: {row[2]} | Bid: ${row[3]} | Status: {row[4]} | Winner: {row[5]}")
    cursor.close()

def manage_items(esql):
    cursor = esql._connection.cursor()
    cursor.execute("SELECT item_id, item_name, category, starting_price, seller_login, item_condition FROM item")
    rows = cursor.fetchall()
    if not rows:
        print("No items found.")
        cursor.close()
        return
    for row in rows:
        print(f"ID: {row[0]} | Item: {row[1]} | Category: {row[2]} | Starting Price: {row[3]} | Seller: {row[4]} | Condition: {row[5]}")
    
    item_id = input("\nEnter item ID to manage: ")
    cursor.execute("SELECT item_id FROM item WHERE item_id = %s", (item_id,))
    if not cursor.fetchone():
        print("Item not found.")
        cursor.close()
        return

    print("1. Remove item")
    print("2. Edit item")
    choice = read_choice()

    if choice == 1:
        cursor.execute("SELECT auction_id, auction_status FROM auction WHERE item_id = %s", (item_id,))
        auction = cursor.fetchone()
        
        if auction and auction[1] == 'Active':
            print("Item has an ongoing auction. Close the auction first.")
            cursor.close()
            return
        
        if auction:
            print("The item you're about to delete contains payment and shipment records.") 
            print("Are you sure you want to proceed?")
            confirmation = input("Enter choice (Y/N): ").upper()
            if confirmation == 'Y':
                auction_id = auction[0]
                cursor.execute("DELETE FROM shipment WHERE auction_id = %s", (auction_id,))
                cursor.execute("DELETE FROM payment WHERE auction_id = %s", (auction_id,))
                cursor.execute("DELETE FROM bid WHERE auction_id = %s", (auction_id,))
                cursor.execute("DELETE FROM auction WHERE auction_id = %s", (auction_id,))
            elif confirmation == 'N':
                print("Item deletion cancelled.")
                cursor.close()
                return
            else:
                print("Invalid input. Item deletion cancelled by default.")
                cursor.close()
                return

            cursor.execute("DELETE FROM auction WHERE item_id = %s", (item_id,))
        
        cursor.execute("DELETE FROM item WHERE item_id = %s", (item_id,))
        esql._connection.commit()
        print("Item removed successfully.")

    elif choice == 2:
        print("What would you like to update?")
        print("1. Item name")
        print("2. Description")
        print("3. Item condition")
        print("4. Category")
        print("5. Image URL")
        choice = read_choice()

        if choice == 1:
            item_name = input("Enter new item name: ")
            cursor.execute("UPDATE item SET item_name = %s WHERE item_id = %s", (item_name, item_id))
        elif choice == 2:
            description = input("Enter new description: ")
            cursor.execute("UPDATE item SET description = %s WHERE item_id = %s", (description, item_id))
        elif choice == 3:
            condition = input("Enter new condition: ")
            cursor.execute("UPDATE item SET item_condition = %s WHERE item_id = %s", (condition, item_id))
        elif choice == 4:
            category = input("Enter new category: ")
            cursor.execute("UPDATE item SET category = %s WHERE item_id = %s", (category, item_id))
        elif choice == 5:
            image_url = input("Enter new image URL: ")
            cursor.execute("UPDATE item SET image_url = %s WHERE item_id = %s", (image_url, item_id))
        else:
            print("Invalid choice.")
            cursor.close()
            return
        esql._connection.commit()
        print("Item updated successfully.")

    cursor.close()

def manage_shipments(esql):
    cursor = esql._connection.cursor()
    cursor.execute("SELECT Shipment.shipment_id, Item.item_name, Shipment.address, Shipment.shipment_status FROM shipment Shipment JOIN auction Auction on Shipment.auction_id = Auction.auction_id JOIN item Item on Auction.item_id = Item.item_id")
    rows = cursor.fetchall()

    if not rows:
        print("There have no shipments currently.")
        cursor.close()
        return
    
    for row in rows:
        print(f"Shipment ID: {row[0]} | Item: {row[1]} | Address: {row[2]} | Status: {row[3]}")
    
    shipment_id = input("Enter Shipment ID to manage: ")

    cursor.execute("SELECT shipment_id FROM shipment WHERE shipment_id = %s", (shipment_id,))
    if not cursor.fetchone():
        print("Shipment not found or shipment ID was invalid.")
        cursor.close()
        return
    
    print("Do you want to modify the shipment?")
    print("1. Mark as Shipped")
    print("2. Mark as Delivered")
    print("3. Mark as Pending")
    print("4. Modify tracking number")
    choice = read_choice()

    if choice == 1:
        cursor.execute("UPDATE shipment SET shipment_status = %s WHERE shipment_id = %s", ('Shipped', shipment_id))
    elif choice == 2:
        cursor.execute("UPDATE shipment SET shipment_status = %s WHERE shipment_id = %s", ('Delivered', shipment_id))
    elif choice == 3:
        cursor.execute("UPDATE shipment SET shipment_status = %s WHERE shipment_id = %s", ('Pending', shipment_id))
    elif choice == 4:
        tracking_number = input("Enter tracking number: ")
        cursor.execute("UPDATE shipment SET tracking_number = %s WHERE shipment_id = %s", (tracking_number, shipment_id))

    esql._connection.commit()
    cursor.close()
            

def admin(esql, user):
    username = user[0]
    role = user[1]
    while True:
        print("ADMIN MENU")
        print("---------")
        print("1. Browse items")
        print("2. Search auctions")
        print("3. View/Edit profile")
        print("4. Manage users")
        print("5. Manage auctions")
        print("6. Manage/Remove items")
        print("7. Manage shipments")
        print("8. Logout")

        choice = read_choice()

        if choice == 1: browse_items(esql)
        elif choice == 2: search_auctions(esql)
        elif choice == 3: modify_profile(esql, username)
        elif choice == 4: manage_users(esql)
        elif choice == 5: monitor_auctions(esql)
        elif choice == 6: manage_items(esql)
        elif choice == 7: manage_shipments(esql)
        elif choice == 8: break
        else: print("Unrecognized choice!")


def main():
    if len(sys.argv) != 4:
        print(
            f"Usage: python {sys.argv[0]} <dbname> <port> <user>",
            file=sys.stderr
        )
        return

    greeting()

    dbname = sys.argv[1]
    dbport = sys.argv[2]
    user   = sys.argv[3]

    esql = None
    try:
        esql = EmbeddedSQL(dbname, dbport, user, "")

        keepon = True
        while keepon:
            print("MAIN MENU")
            print("---------")
            print("1. Login as existing user")
            print("2. Register new user")
            print("3. I forgot my password")
            print("4. < EXIT")

            choice = read_choice()

            if choice == 1: 
                user = query_login(esql)
                if user:
                    role = user[1]
                    if role == 'Buyer': buyer(esql, user)
                    elif role == 'Seller': seller(esql, user)
                    elif role == 'Admin': admin(esql, user)

            elif choice == 2: query_register(esql)
            elif choice == 3: query_reset(esql)
            elif choice == 4: keepon = False
            else: print("Unrecognized choice!")

    except Exception as e:
        print(e, file=sys.stderr)
    finally:
        if esql is not None:
            print("Disconnecting from database...", end="")
            esql.cleanup()
            print("Done\n\nBye!")


if __name__ == "__main__":
    main()
