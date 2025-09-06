from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from decimal import Decimal

from .models import Product, Cart, CartItem, Order, OrderItem


class ProductModelTest(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Test Product",
            description="A test product",
            price=Decimal('19.99'),
            stock_quantity=10
        )

    def test_product_creation(self):
        self.assertEqual(self.product.name, "Test Product")
        self.assertEqual(self.product.price, Decimal('19.99'))
        self.assertEqual(self.product.stock_quantity, 10)
        self.assertTrue(self.product.is_active)
        self.assertTrue(self.product.is_in_stock)

    def test_product_out_of_stock(self):
        self.product.stock_quantity = 0
        self.product.save()
        self.assertFalse(self.product.is_in_stock)

    def test_product_str(self):
        self.assertEqual(str(self.product), "Test Product")


class CartModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.product1 = Product.objects.create(
            name="Product 1",
            price=Decimal('10.00'),
            stock_quantity=5
        )
        self.product2 = Product.objects.create(
            name="Product 2", 
            price=Decimal('20.00'),
            stock_quantity=3
        )
        self.cart = Cart.objects.create(user=self.user)

    def test_cart_creation(self):
        self.assertEqual(self.cart.user, self.user)
        self.assertEqual(self.cart.total_items, 0)
        self.assertEqual(self.cart.total_price, 0)

    def test_cart_with_items(self):
        CartItem.objects.create(cart=self.cart, product=self.product1, quantity=2)
        CartItem.objects.create(cart=self.cart, product=self.product2, quantity=1)
        
        self.assertEqual(self.cart.total_items, 3)
        self.assertEqual(self.cart.total_price, Decimal('40.00'))

    def test_cart_clear(self):
        CartItem.objects.create(cart=self.cart, product=self.product1, quantity=2)
        self.assertEqual(self.cart.total_items, 2)
        
        self.cart.clear()
        self.assertEqual(self.cart.total_items, 0)


class ProductAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.product1 = Product.objects.create(
            name="Product 1",
            description="First product",
            price=Decimal('15.99'),
            stock_quantity=10
        )
        self.product2 = Product.objects.create(
            name="Product 2",
            description="Second product",
            price=Decimal('25.99'),
            stock_quantity=0
        )
        self.inactive_product = Product.objects.create(
            name="Inactive Product",
            price=Decimal('5.99'),
            stock_quantity=5,
            is_active=False
        )

    def test_product_list(self):
        url = reverse('product-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 2)  # Only active products

    def test_product_detail(self):
        url = reverse('product-detail', kwargs={'pk': self.product1.pk})
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], "Product 1")
        self.assertEqual(response.data['price'], '15.99')

    def test_product_filter_in_stock(self):
        url = reverse('product-list')
        response = self.client.get(url, {'in_stock': 'true'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)  # Only product1 is in stock


class CartAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.product = Product.objects.create(
            name="Test Product",
            price=Decimal('19.99'),
            stock_quantity=10
        )
        self.client.force_authenticate(user=self.user)

    def test_get_empty_cart(self):
        url = reverse('cart-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_items'], 0)
        self.assertEqual(response.data['total_price'], '0.00')

    def test_add_item_to_cart(self):
        url = reverse('cart-add-item')
        data = {
            'product_id': self.product.id,
            'quantity': 2
        }
        response = self.client.post(url, data)
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['total_items'], 2)
        self.assertEqual(response.data['total_price'], '39.98')

    def test_add_item_insufficient_stock(self):
        url = reverse('cart-add-item')
        data = {
            'product_id': self.product.id,
            'quantity': 15  # More than stock quantity
        }
        response = self.client.post(url, data)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_add_item_twice_updates_quantity(self):
        url = reverse('cart-add-item')
        data = {
            'product_id': self.product.id,
            'quantity': 2
        }
        
        # Add first time
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['total_items'], 2)
        
        # Add second time
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['total_items'], 4)

    def test_update_cart_item(self):
        # First add an item
        cart = Cart.objects.create(user=self.user)
        cart_item = CartItem.objects.create(
            cart=cart, 
            product=self.product, 
            quantity=2
        )
        
        url = reverse('cart-update-item')
        data = {'item_id': cart_item.id, 'quantity': 5}
        response = self.client.patch(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_items'], 5)

    def test_remove_cart_item(self):
        # First add an item
        cart = Cart.objects.create(user=self.user)
        cart_item = CartItem.objects.create(
            cart=cart, 
            product=self.product, 
            quantity=2
        )
        
        url = reverse('cart-remove-item')
        data = {'item_id': cart_item.id}
        response = self.client.delete(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_items'], 0)

    def test_clear_cart(self):
        # First add items
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=2)
        
        url = reverse('cart-clear')
        response = self.client.delete(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_items'], 0)

    def test_validate_cart_valid(self):
        # Add valid item to cart
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=2)
        
        url = reverse('cart-validate')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_valid'])
        self.assertEqual(len(response.data['errors']), 0)

    def test_validate_cart_empty(self):
        url = reverse('cart-validate')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['is_valid'])
        self.assertIn('Cart is empty', response.data['errors'])

    def test_validate_cart_insufficient_stock(self):
        # Add item with quantity exceeding stock
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=15)
        
        url = reverse('cart-validate')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['is_valid'])
        self.assertTrue(any('available' in error for error in response.data['errors']))

    def test_cart_requires_authentication(self):
        self.client.force_authenticate(user=None)
        url = reverse('cart-list')
        response = self.client.get(url)
        
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])


class OrderAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.product1 = Product.objects.create(
            name="Product 1",
            price=Decimal('10.00'),
            stock_quantity=10
        )
        self.product2 = Product.objects.create(
            name="Product 2",
            price=Decimal('20.00'),
            stock_quantity=5
        )
        self.client.force_authenticate(user=self.user)

    def test_create_order_from_cart(self):
        # First add items to cart
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product1, quantity=2)
        CartItem.objects.create(cart=cart, product=self.product2, quantity=1)
        
        url = reverse('orders-create-from-cart')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['total_amount'], '40.00')
        self.assertEqual(len(response.data['items']), 2)
        
        # Check that stock was updated
        self.product1.refresh_from_db()
        self.product2.refresh_from_db()
        self.assertEqual(self.product1.stock_quantity, 8)
        self.assertEqual(self.product2.stock_quantity, 4)
        
        # Check that cart was cleared
        cart.refresh_from_db()
        self.assertEqual(cart.total_items, 0)

    def test_create_order_empty_cart(self):
        # Create an empty cart first
        Cart.objects.create(user=self.user)
        
        url = reverse('orders-create-from-cart')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Cart is empty', response.data['error'])

    def test_create_order_no_cart(self):
        url = reverse('orders-create-from-cart')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('No cart found', response.data['error'])

    def test_create_order_insufficient_stock(self):
        # Create cart with item exceeding stock
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product1, quantity=15)
        
        url = reverse('orders-create-from-cart')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Cart validation failed', response.data['error'])

    def test_list_user_orders(self):
        # Create an order first
        order = Order.objects.create(
            user=self.user,
            total_amount=Decimal('50.00')
        )
        OrderItem.objects.create(
            order=order,
            product=self.product1,
            quantity=2,
            price=self.product1.price
        )
        
        url = reverse('orders-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['total_amount'], '50.00')

    def test_order_detail(self):
        # Create an order first
        order = Order.objects.create(
            user=self.user,
            total_amount=Decimal('30.00')
        )
        
        url = reverse('orders-detail', kwargs={'pk': order.pk})
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_amount'], '30.00')

    def test_orders_require_authentication(self):
        self.client.force_authenticate(user=None)
        url = reverse('orders-list')
        response = self.client.get(url)
        
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])
