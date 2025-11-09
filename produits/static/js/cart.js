// cart.js

var updateBtns = document.getElementsByClassName('update-cart')

for (i = 0; i < updateBtns.length; i++) {
    updateBtns[i].addEventListener('click', function(){
        var productId = this.dataset.product
        var action = this.dataset.action
        console.log('productId:', productId, 'Action:', action)
        console.log('USER:', user)

        if (user == 'AnonymousUser'){
            console.log('User is not authenticated. Calling addCookieItem...')
            // 🔥 APPEL DE LA FONCTION POUR GÉRER LE PANIER INVITÉ VIA COOKIE
            addCookieItem(productId, action)
            
        }else{
            updateUserOrder(productId, action)
        }
    })
}

// =================================================================
// FONCTION : GESTION DU PANIER PAR COOKIE (Invité)
// =================================================================
// Cette fonction utilise la variable globale 'cart' définie dans main.html

function addCookieItem(productId, action){
    
    if (action == 'add'){
        if (cart[productId] == undefined){
            // Ajout initial
            cart[productId] = {'quantity':1}

        }else{
            // Incrémentation
            cart[productId]['quantity'] += 1
        }
    }

    if (action == 'remove'){
        // Décrémentation
        cart[productId]['quantity'] -= 1

        if (cart[productId]['quantity'] <= 0){
            console.log('Item should be deleted from cookie')
            delete cart[productId];
        }
    }
    
    // 1. Définir une date d'expiration pour 7 jours pour éviter les problèmes de cache
    var date = new Date();
    date.setTime(date.getTime() + (7*24*60*60*1000)); 
    var expires = "; expires=" + date.toUTCString();

    // 2. Met à jour le cookie avec l'objet 'cart' modifié
    document.cookie ='cart=' + JSON.stringify(cart) + expires + ";path=/"
    
    console.log('NEW CART STATE (before reload):', cart); 
    
    // Recharge la page
    location.reload()
}

// =================================================================
// FONCTION : GESTION DU PANIER PAR BASE DE DONNÉES (Connecté)
// =================================================================

function updateUserOrder(productId, action){
    console.log('User is authenticated, sending data to server...')

    var url = '/update_item/'

    fetch(url, {
        method:'POST',
        headers:{
            'Content-Type':'application/json',
            'X-CSRFToken':csrftoken,
        }, 
        body:JSON.stringify({'productId':productId, 'action':action})
    })
    .then((response) => {
       return response.json();
    })
    .then((data) => {
         location.reload()
    });
}