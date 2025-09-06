# Django REST API - E-commerce System

A Django REST API built with Django REST Framework (DRF) that provides a complete e-commerce backend with product listing, cart management, and order processing.

## Features

- **Product Management**: List and retrieve products with stock tracking
- **Cart Management**: Add items, update quantities, remove items, and validate cart contents
- **Order Processing**: Create orders from cart with automatic stock updates
- **Authentication**: User-based cart and order management
- **Comprehensive Testing**: Full test coverage for all API endpoints

## API Endpoints

### Products

- `GET /api/products/` - List all active products
- `GET /api/products/{id}/` - Get product details
- `GET /api/products/?in_stock=true` - Filter products by stock availability

### Cart Management

- `GET /api/cart/` - Get current user's cart
- `POST /api/cart/add_item/` - Add item to cart
- `PATCH /api/cart/items/{item_id}/` - Update cart item quantity
- `DELETE /api/cart/items/{item_id}/` - Remove item from cart
- `DELETE /api/cart/clear/` - Clear all cart items
- `GET /api/cart/validate/` - Validate cart contents

### Orders

- `GET /api/orders/` - List user's orders
- `GET /api/orders/{id}/` - Get order details
- `POST /api/orders/create_from_cart/` - Create order from current cart

## Models

### Product

- Name, description, price
- Stock quantity tracking
- Active/inactive status
- Created/updated timestamps

### Cart & CartItem

- One cart per user
- Multiple items per cart
- Quantity validation against stock
- Automatic total calculations

### Order & OrderItem

- Order history tracking
- Status management (pending, processing, shipped, delivered, cancelled)
- Price preservation at time of order
- Automatic stock deduction

## Setup Instructions

1. **Install Dependencies** (using uv as package manager):

   ```bash
   uv pip install -r requirements.txt
   ```

2. **Database Setup**:

   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

3. **Create Superuser**:

   ```bash
   python manage.py createsuperuser
   ```

4. **Run Development Server**:

   ```bash
   python manage.py runserver
   ```

5. **Run Tests**:

   ```bash
   python manage.py test
   ```

## Usage Examples

### Adding Items to Cart

```bash
# Add 2 units of product ID 1 to cart
curl -X POST http://localhost:8000/api/cart/add_item/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"product_id": 1, "quantity": 2}'
```

### Validating Cart

```bash
# Check if cart is valid for checkout
curl -X GET http://localhost:8000/api/cart/validate/ \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Creating Order

```bash
# Create order from current cart
curl -X POST http://localhost:8000/api/orders/create_from_cart/ \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## Key Features

### Cart Validation

- Checks product availability
- Validates stock quantities
- Ensures products are still active
- Returns detailed error messages

### Stock Management

- Automatic stock updates on order creation
- Prevents overselling
- Real-time stock validation

### Atomic Transactions

- Order creation is atomic
- Stock updates and cart clearing happen together
- Rollback on any failure

### Comprehensive Testing

- Model tests for business logic
- API tests for all endpoints
- Authentication and permission testing
- Edge case coverage

## Architecture

The API is built using Django REST Framework viewsets:

- **ProductViewSet**: ReadOnlyModelViewSet for product operations
- **CartViewSet**: Custom ViewSet for cart management with custom actions
- **OrderViewSet**: ReadOnlyModelViewSet with custom order creation action

All viewsets include proper authentication, validation, and error handling.
