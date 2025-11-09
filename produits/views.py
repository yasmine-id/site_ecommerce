from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
import json
import datetime
from .models import * # Assurez-vous que tous vos modèles sont importés (Product, Order, OrderItem, Customer, ShippingAddress)

# =======================================================================
# 1. FONCTIONS UTILITAIRES POUR GÉRER LE PANIER INVITÉ (COOKIES)
# =======================================================================

def cookieCart(request):
    """Lit les données du panier dans le cookie et les structure pour le template."""
    try:
        cart = json.loads(request.COOKIES.get('cart', '{}'))
    except json.JSONDecodeError: # Gérer les cookies mal formés
        cart = {}
    
    items = []
    order = {'get_cart_total': 0, 'get_cart_items': 0, 'shipping': False}
    cartItems = 0

    for product_id_str, item_data in cart.items():
        try:
            product_id = int(product_id_str)
            product = Product.objects.get(id=product_id) 
            quantity = item_data.get('quantity', 0) # Utiliser .get pour éviter KeyError si 'quantity' est manquant
            
            # Assurez-vous que la quantité est un entier positif
            if not isinstance(quantity, int) or quantity <= 0:
                continue # Passer cet article si la quantité est invalide

            cartItems += quantity
            total = (product.price * quantity)

            order['get_cart_total'] += total
            order['get_cart_items'] += quantity

            item = {
                'product': {
                    'id': product.id,
                    'name': product.name,
                    'price': product.price,
                    'imageURL': product.imageURL,
                    'digital': product.digital,
                },
                'quantity': quantity,
                'get_total': total,
            }
            items.append(item)

            if product.digital == False:
                order['shipping'] = True
        except Product.DoesNotExist:
            print(f"Produit ID {product_id_str} dans le cookie n'existe plus.")
            # Envisagez de mettre à jour le cookie ici pour supprimer les produits inexistants
        except Exception as e:
            print(f"Erreur lors du traitement d'un article du cookie (ID: {product_id_str}): {e}")
            
    return {'cartItems': cartItems, 'order': order, 'items': items}

def cookieData(request):
    """Fournit les données du panier, soit par l'utilisateur connecté, soit par le cookie."""
    if request.user.is_authenticated:
        customer = request.user.customer
        order, created = Order.objects.get_or_create(customer=customer, complete=False)
        items = order.orderitem_set.all()
        cartItems = order.get_cart_items
    else:
        cookie_data = cookieCart(request)
        cartItems = cookie_data['cartItems']
        order = cookie_data['order']
        items = cookie_data['items']
    return {'cartItems': cartItems, 'order': order, 'items': items}

# =======================================================================
# 2. VUES DE NAVIGATION et AFFICHAGE
# =======================================================================

def home_design(request):
    data = cookieData(request)
    cartItems = data['cartItems']
    products = Product.objects.filter(category='home_design')
    context = {'products': products, 'cartItems': cartItems}
    return render(request, 'store/home_design.html', context)

def shop(request):
    data = cookieData(request)
    cartItems = data['cartItems']
    products = Product.objects.filter(category='shop')
    context = {'products': products, 'cartItems': cartItems}
    return render(request, 'store/shop.html', context)

def home(request):
    data = cookieData(request)
    cartItems = data['cartItems']
    context = {'cartItems': cartItems}
    return render(request, 'store/home.html', context)

def product_detail(request, product_id):
    data = cookieData(request)
    cartItems = data['cartItems']
    product = get_object_or_404(Product, id=product_id)
    context = {'product': product, 'cartItems': cartItems}
    return render(request, 'store/product_detail.html', context)

def cart(request):
    data = cookieData(request)
    items = data['items']
    order = data['order']
    cartItems = data['cartItems']
    context = {'items': items, 'order': order, 'cartItems': cartItems}
    return render(request, 'store/cart.html', context)

def checkout(request):
    data = cookieData(request)
    items = data['items']
    order = data['order']
    cartItems = data['cartItems']
    context = {'items': items, 'order': order, 'cartItems': cartItems}
    return render(request, 'store/checkout.html', context)

# =======================================================================
# 3. VUES DE MISE À JOUR & PROCESSUS DE COMMANDE
# =======================================================================

def updateItem(request):
    """Gère la mise à jour pour les utilisateurs CONNECTÉS (base de données)."""
    data = json.loads(request.body)
    productId = data['productId']
    action = data['action']

    if not request.user.is_authenticated:
        return JsonResponse('Item update managed by client (guest)', safe=False)

    customer = request.user.customer
    product = get_object_or_404(Product, id=productId) # Utiliser get_object_or_404
    order, created = Order.objects.get_or_create(customer=customer, complete=False)

    orderItem, created = OrderItem.objects.get_or_create(order=order, product=product)

    if action == 'add':
        orderItem.quantity += 1
    elif action == 'remove':
        orderItem.quantity -= 1

    orderItem.save()

    if orderItem.quantity <= 0:
        orderItem.delete()

    return JsonResponse('Item was added/removed (authenticated user)', safe=False)

# --- NOUVELLE FONCTION POUR L'ENVOI D'EMAIL ---
def send_order_confirmation_email(order, customer_email, customer_name, items_in_order):
    """
    Envoie un e-mail de confirmation de commande.
    :param order: L'objet Order de Django.
    :param customer_email: L'adresse email du client.
    :param customer_name: Le nom du client.
    :param items_in_order: Une liste d'objets OrderItem associés à la commande.
    """
    subject = f'Confirmation de votre commande #{order.transaction_id}'
    from_email = settings.DEFAULT_FROM_EMAIL
    recipient_list = [customer_email]

    # Récupérer l'adresse de livraison si elle existe
    shipping_address = None
    if order.shippingaddress_set.exists():
        shipping_address = order.shippingaddress_set.first()

    # Générer le contenu HTML de l'e-mail
    html_message = render_to_string('store/order_confirmation_email.html', {
        'order': order,
        'customer_name': customer_name,
        'items': items_in_order,
        'shipping_address': shipping_address,
    })

    # Générer le contenu texte brut de l'e-mail
    plain_message = (
        f"Bonjour {customer_name},\n\n"
        f"Merci pour votre commande sur notre site. Voici les détails de votre commande #{order.transaction_id}:\n\n"
        f"Articles commandés:\n"
    )
    for item in items_in_order:
        plain_message += f"- {item.product.name} x {item.quantity} = {item.get_total}€\n" # Assurez-vous que get_total est disponible sur OrderItem

    plain_message += f"\nTotal: {order.get_cart_total}€\n\n"
    
    if shipping_address:
        plain_message += (
            f"Adresse de livraison:\n"
            f"{shipping_address.address}\n"
            f"{shipping_address.zipcode} {shipping_address.city}\n"
            f"{shipping_address.state}\n"
        )
        if hasattr(shipping_address, 'country') and shipping_address.country: # Si vous ajoutez un champ country plus tard
            plain_message += f"{shipping_address.country}\n"
        plain_message += "\n"

    plain_message += "Cordialement,\nL'équipe de Mon Site E-commerce"

    try:
        send_mail(
            subject,
            plain_message,
            from_email,
            recipient_list,
            html_message=html_message,
            fail_silently=False # Très important en développement pour voir les erreurs
        )
        print(f"E-mail de confirmation envoyé à {customer_email} pour la commande {order.transaction_id}")
    except Exception as e:
        # Relancez l'exception pour la capturer dans processOrder et la logguer
        raise e

@csrf_exempt
def processOrder(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            
            transaction_id = datetime.datetime.now().timestamp()
            form_data = data['form']
            shipping_data = data['shipping']
            total = float(data['total']) 

            customer_email = form_data.get('email') # Utiliser .get pour éviter KeyError
            customer_name = form_data.get('name') # Utiliser .get pour éviter KeyError

            if not customer_email or not customer_name:
                raise ValueError("Nom ou email du client manquant dans les données du formulaire.")
            
            # Déclarer order et items_in_order pour qu'ils soient accessibles plus tard
            order = None
            items_in_order = []

            if request.user.is_authenticated:
                customer = request.user.customer
                order, created = Order.objects.get_or_create(customer=customer, complete=False)
                
                # Mise à jour des informations client
                customer.name = customer_name 
                customer.email = customer_email
                customer.save()
                
                order.transaction_id = transaction_id
                
                # Re-calcul du total côté serveur pour la sécurité
                # C'est une mesure de sécurité cruciale ! Ne pas se fier au total du frontend.
                server_calculated_total = sum(item.get_total for item in order.orderitem_set.all())
                
                if total == server_calculated_total: # Valider le total
                    order.complete = True
                else:
                    print(f"Alerte de sécurité: Total frontend ({total}) ne correspond pas au total backend ({server_calculated_total}) pour la commande {order.id}.")
                    # Gérer cette situation: annuler la commande, ajuster le total, alerter un administrateur, etc.
                    # Pour l'instant, nous allons quand même marquer comme complète mais c'est une faille potentielle.
                    order.complete = False # Ou refusez carrément la commande
                    return JsonResponse({'status': 'error', 'message': 'Erreur de validation du total de la commande. Veuillez réessayer.'}, status=400)
                
                order.save()
                
                items_in_order = order.orderitem_set.all()

                if order.shipping and shipping_data: # Vérifier que shipping_data existe
                    ShippingAddress.objects.create(
                        customer=customer,
                        order=order,
                        address=shipping_data.get('address'),
                        city=shipping_data.get('city'),
                        state=shipping_data.get('state'),
                        zipcode=shipping_data.get('zipcode'),
                        # country=shipping_data.get('country'), # Si le modèle l'accepte
                    )
            else: # Logique pour l'utilisateur INVITÉ
                cookie_data_guest = cookieCart(request) # Utilisez un nom distinct pour éviter la confusion
                guest_items = cookie_data_guest['items']
                order_cookie = cookie_data_guest['order']

                customer, created = Customer.objects.get_or_create(
                    email=customer_email,
                    defaults={'name': customer_name} 
                )
                if not created: # Mettre à jour le nom si l'objet existait déjà
                    customer.name = customer_name
                    customer.save()

                order = Order.objects.create(
                    customer=customer, 
                    complete=False, 
                    transaction_id=transaction_id
                )
                
                for item_data_cookie in guest_items:
                    product = get_object_or_404(Product, id=int(item_data_cookie['product']['id']))
                    order_item = OrderItem.objects.create(
                        product=product,
                        order=order,
                        quantity=item_data_cookie['quantity']
                    )
                    items_in_order.append(order_item) # Ajouter à la liste pour l'email
                
                # Re-calcul du total côté serveur pour la sécurité (pour les invités aussi)
                server_calculated_total = sum(item.get_total for item in items_in_order)

                if total == server_calculated_total: 
                    order.complete = True
                else:
                    print(f"Alerte de sécurité: Total frontend ({total}) ne correspond pas au total backend ({server_calculated_total}) pour la commande {order.id} (invité).")
                    order.complete = False 
                    return JsonResponse({'status': 'error', 'message': 'Erreur de validation du total de la commande. Veuillez réessayer.'}, status=400)
                
                order.save()

                if order_cookie['shipping'] and shipping_data:
                    ShippingAddress.objects.create(
                        customer=customer,
                        order=order,
                        address=shipping_data.get('address'),
                        city=shipping_data.get('city'),
                        state=shipping_data.get('state'),
                        zipcode=shipping_data.get('zipcode'),
                        # country=shipping_data.get('country'), # Si le modèle l'accepte
                    )
            
            # --- Envoi de l'e-mail APRÈS que la commande et les OrderItems sont créés/mis à jour ---
            try:
                if order and items_in_order:
                    send_order_confirmation_email(order, customer_email, customer_name, items_in_order)
                else:
                    print("AVERTISSEMENT: Commande ou articles non disponibles pour l'envoi d'e-mail.")
            except Exception as e:
                print(f"Erreur CRUCIALE lors de l'envoi de l'e-mail de confirmation: {e}")
                # En production, vous voudriez peut-être enregistrer cette erreur dans un journal
                # ou envoyer une notification à l'administrateur, mais la commande est tout de même valide.
                pass 

            return JsonResponse({'status': 'success', 'message': 'Order processed successfully', 'order_id': order.transaction_id})
            
        except Product.DoesNotExist:
            print("Erreur: Produit dans le panier introuvable lors de processOrder.")
            return JsonResponse({'status': 'error', 'message': 'Un ou plusieurs produits de votre panier ne sont plus disponibles.'}, status=400)
        except ValueError as ve: # Capture les erreurs de validation des données du formulaire
            print(f"Erreur de validation dans processOrder: {ve}")
            return JsonResponse({'status': 'error', 'message': str(ve)}, status=400)
        except Exception as e:
            print("Erreur inattendue dans processOrder:", e)
            return JsonResponse({'status': 'error', 'message': f"Une erreur interne est survenue: {e}"}, status=500)
    
    return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)