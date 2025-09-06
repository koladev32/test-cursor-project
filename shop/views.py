from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.contrib.auth.models import User

from .models import Product, Cart, CartItem, Order, OrderItem
from .serializers import (
    ProductSerializer, CartSerializer, CartItemSerializer, 
    AddToCartSerializer, UpdateCartItemSerializer, OrderSerializer,
    CartValidationSerializer
)


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for listing and retrieving products.
    Only read operations are allowed (list, retrieve).
    """
    queryset = Product.objects.filter(is_active=True)
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        queryset = super().get_queryset()
        # Optional filtering by stock availability
        in_stock = self.request.query_params.get('in_stock', None)
        if in_stock is not None:
            if in_stock.lower() in ['true', '1']:
                queryset = queryset.filter(stock_quantity__gt=0)
        return queryset


class CartViewSet(viewsets.ViewSet):
    """
    ViewSet for cart management operations.
    Provides cart retrieval, adding items, updating quantities, and validation.
    """
    permission_classes = [IsAuthenticated]

    def get_or_create_cart(self, user):
        """Get or create cart for the user"""
        cart, created = Cart.objects.get_or_create(user=user)
        return cart

    def list(self, request):
        """Get the current user's cart"""
        cart = self.get_or_create_cart(request.user)
        serializer = CartSerializer(cart)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def add_item(self, request):
        """Add an item to the cart"""
        serializer = AddToCartSerializer(data=request.data)
        if serializer.is_valid():
            cart = self.get_or_create_cart(request.user)
            product_id = serializer.validated_data['product_id']
            quantity = serializer.validated_data['quantity']
            
            product = get_object_or_404(Product, id=product_id, is_active=True)
            
            # Check if item already exists in cart
            cart_item, created = CartItem.objects.get_or_create(
                cart=cart,
                product=product,
                defaults={'quantity': quantity}
            )
            
            if not created:
                # Item exists, update quantity
                new_quantity = cart_item.quantity + quantity
                if new_quantity > product.stock_quantity:
                    return Response(
                        {'error': f'Cannot add {quantity} more items. Only {product.stock_quantity - cart_item.quantity} more can be added.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                cart_item.quantity = new_quantity
                cart_item.save()
            
            cart_serializer = CartSerializer(cart)
            return Response(cart_serializer.data, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['patch'])
    def update_item(self, request):
        """Update quantity of a cart item"""
        item_id = request.data.get('item_id')
        if not item_id:
            return Response({'error': 'item_id is required'}, status=status.HTTP_400_BAD_REQUEST)
            
        cart = self.get_or_create_cart(request.user)
        cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
        
        serializer = UpdateCartItemSerializer(cart_item, data=request.data)
        if serializer.is_valid():
            cart_item.quantity = serializer.validated_data['quantity']
            cart_item.save()
            
            cart_serializer = CartSerializer(cart)
            return Response(cart_serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['delete'])
    def remove_item(self, request):
        """Remove an item from the cart"""
        item_id = request.data.get('item_id')
        if not item_id:
            return Response({'error': 'item_id is required'}, status=status.HTTP_400_BAD_REQUEST)
            
        cart = self.get_or_create_cart(request.user)
        cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
        cart_item.delete()
        
        cart_serializer = CartSerializer(cart)
        return Response(cart_serializer.data)

    @action(detail=False, methods=['delete'])
    def clear(self, request):
        """Clear all items from the cart"""
        cart = self.get_or_create_cart(request.user)
        cart.clear()
        
        cart_serializer = CartSerializer(cart)
        return Response(cart_serializer.data)

    @action(detail=False, methods=['get'])
    def validate(self, request):
        """Validate cart contents and return validation status"""
        cart = self.get_or_create_cart(request.user)
        errors = []
        is_valid = True

        if not cart.items.exists():
            errors.append("Cart is empty")
            is_valid = False

        for item in cart.items.all():
            if not item.product.is_active:
                errors.append(f"Product '{item.product.name}' is no longer available")
                is_valid = False
            elif item.quantity > item.product.stock_quantity:
                errors.append(
                    f"Only {item.product.stock_quantity} units of '{item.product.name}' available, "
                    f"but {item.quantity} requested"
                )
                is_valid = False
            elif item.product.stock_quantity == 0:
                errors.append(f"Product '{item.product.name}' is out of stock")
                is_valid = False

        validation_data = {
            'is_valid': is_valid,
            'errors': errors,
            'total_items': cart.total_items,
            'total_price': cart.total_price
        }

        serializer = CartValidationSerializer(validation_data)
        return Response(serializer.data)


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for order management.
    Provides order listing, retrieval, and creation from cart.
    """
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user)

    @action(detail=False, methods=['post'])
    def create_from_cart(self, request):
        """Create an order from the current cart"""
        try:
            cart = Cart.objects.get(user=request.user)
        except Cart.DoesNotExist:
            return Response(
                {'error': 'No cart found'}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        if not cart.items.exists():
            return Response(
                {'error': 'Cart is empty'}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate cart before creating order
        validation_errors = []
        for item in cart.items.all():
            if not item.product.is_active:
                validation_errors.append(f"Product '{item.product.name}' is no longer available")
            elif item.quantity > item.product.stock_quantity:
                validation_errors.append(
                    f"Only {item.product.stock_quantity} units of '{item.product.name}' available"
                )

        if validation_errors:
            return Response(
                {'error': 'Cart validation failed', 'details': validation_errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Create order atomically
        with transaction.atomic():
            # Create the order
            order = Order.objects.create(
                user=request.user,
                total_amount=cart.total_price
            )

            # Create order items and update stock
            for cart_item in cart.items.all():
                OrderItem.objects.create(
                    order=order,
                    product=cart_item.product,
                    quantity=cart_item.quantity,
                    price=cart_item.product.price  # Store current price
                )
                
                # Update product stock
                product = cart_item.product
                product.stock_quantity -= cart_item.quantity
                product.save()

            # Clear the cart
            cart.clear()

        serializer = OrderSerializer(order)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
