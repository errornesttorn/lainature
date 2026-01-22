
import { session } from '$lib/stores/session';
import { reason_for_log_out } from "$lib/stores/session";
import { get } from 'svelte/store';
import { goto } from '$app/navigation';
import { base } from '$app/paths';

// const BACKENAPI_URL = "http://localhost:5003/"
const BACKENAPI_URL = "https://deloreg.pl/lainature/api/"

export async function oauth2_discord(discord_code) {
    return await fetch(BACKENAPI_URL + `oauth2/discord?discord_code=${discord_code}`);
}

export async function oauth2_roblox(roblox_code) {
    return await fetch(BACKENAPI_URL + `oauth2/roblox?roblox_code=${roblox_code}`);
}

export async function oauth2_paypal(paypal_code) {
    return await fetch(BACKENAPI_URL + `oauth2/paypal?paypal_code=${paypal_code}`);
}

export async function apiFetch(endpoint_url, options = {}, multiform = false) {
    const token = get(session);

    let headers = {
        ...options.headers,
        'Content-Type': 'application/json'
    };

    if (token) {
        headers = {
            ...options.headers,
            'Content-Type': 'application/json',
            ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        };
    }

    if (multiform) {
        headers = {
            ...options.headers,
            ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        };
    }

    try {
        const response = await fetch(BACKENAPI_URL + endpoint_url, {
            ...options,
            headers
        });

        const data = await response.json();

        if (response.status == 401 && endpoint_url != 'register' && endpoint_url != 'login') {
            // if the token is present
            if (session != null) {
                // reason_for_log_out.set('Your session is no longer valid. Your account may have been deleted or your password changed');
                reason_for_log_out.set('You need to log in to use Schnappschussjäger');
                session.set(null);
            } else { // if not
                reason_for_log_out.set('You need to log in to use Schnappschussjäger');
                session.set(null);
            }
            goto(base + "/login");
        }

        if (!response.ok && !('error' in data)) {
            data.error = 'API returned an unexpected error without the standard error field. This might be an issue with the server';
        }

        return data;
    } catch (err) {
        return {error: 'App could\'t reach the server. Most likely an issue with connection'};
    } 
}

// Should redirect to the main page. If it returns then it must mean something went wrong and thus it always returns an error message
export async function register_with_file(user_handle, username, password, file, bio, encripted_discord_token=null, encripted_roblox_token=null, encripted_paypal_token=null) {

    const formData = new FormData();
    formData.append('photo', file);
    formData.append('user_handle', user_handle);
    formData.append('username', username);
    formData.append('password', password);
    formData.append('bio', bio);
    formData.append('encripted_discord_token', encripted_discord_token);
    formData.append('encripted_roblox_token', encripted_roblox_token);
    formData.append('encripted_paypal_token', encripted_paypal_token);

    const res = await apiFetch(
        `register`, {
            method: 'POST',
            body: formData
        },
        true
    );

    if (res.error != null) {
        return res.error;
    }

    // Success
    reason_for_log_out.set(null);
    session.set(res.token); // Set token globally
    goto(base + "/");

}

export async function register_without_file(user_handle, username, password, bio, encripted_discord_token=null, encripted_roblox_token=null, encripted_paypal_token=null) {

    const res = await apiFetch('register', {
        method: 'POST',
        body: JSON.stringify({
            "user_handle": user_handle,
            "username": username,
            "password": password,
            "bio": bio,
            "encripted_discord_token": encripted_discord_token,
            "encripted_roblox_token": encripted_roblox_token,
            "encripted_paypal_token": encripted_paypal_token
        })
    });

    if (res.error != null) {
        return res.error;
    }

    // Success
    reason_for_log_out.set(null);
    session.set(res.token); // Set token globally
    goto(base + "/");

}

export async function login(user_handle, password) {

    const res = await apiFetch('login', {
        method: 'POST',
        body: JSON.stringify({
            "user_handle": user_handle,
            "password": password
        })
    });

    if (res.error != null) {
        return res.error;
    }

    // Success
    reason_for_log_out.set(null);
    session.set(res.token); // Set token globally
    goto(base + "/");

}

export async function logout() {

    const res = await apiFetch('logout', {
        method: 'POST'
    });

    if (res.error != null) {
        return res.error;
    }

    // Success
    reason_for_log_out.set('You have successfully logged out');
    session.set(null);
    goto(base + "/login");
        

}

// TODO: PATCH account password

export async function account_update_details(file, username, bio) {
    const formData = new FormData();
    formData.append('photo', file);
    formData.append('username', username);
    formData.append('bio', bio);
    return await apiFetch(
        `account`, {
            method: 'PATCH',
            body: formData
        },
        true
    );
}

export async function account_delete(password) {
    const res = await apiFetch('account', {
        method: 'DELETE',
        body: JSON.stringify({
            "password": password
        })
    });

    if (res.error != null) {
        return res.error;
    }

    // Success
    reason_for_log_out.set('You have successfully deleted your account');
    session.set(null);
    goto(base + "/login");
}

export async function me_get() {
    let res = await apiFetch('me', {
        method: 'GET'
    });
    return res;
}

export async function user_get(user_handle) {
    return await apiFetch(`users/${user_handle}`, {
        method: 'GET'
    });
}

export async function following_get(user_handle, cursor, limit=20) {

    if (cursor != null) {
        var res = await apiFetch(`users/${user_handle}/following?limit=${limit}&cursor=` + cursor, {
            method: 'GET'
        });
    } else {
        var res = await apiFetch(`users/${user_handle}/following?limit=${limit}`, {
            method: 'GET'
        });
    }
    
    return await res;
}

export async function followers_get(user_handle, cursor, limit=20) {

    if (cursor != null) {
        var res = await apiFetch(`users/${user_handle}/followers?limit=${limit}&cursor=` + cursor, {
            method: 'GET'
        });
    } else {
        var res = await apiFetch(`users/${user_handle}/followers?limit=${limit}`, {
            method: 'GET'
        });
    }
    
    return await res;
}

export async function follow_create(user_handle) {
    return await apiFetch(`users/${user_handle}/follow`, {
        method: 'POST'
    });
}

export async function follow_delete(user_handle) {
    return await apiFetch(`users/${user_handle}/follow`, {
        method: 'DELETE'
    });
}

export async function post_create(file, caption) {
    const formData = new FormData();
    formData.append('photo', file);
    formData.append('caption', caption);
    return await apiFetch(
        `posts`, {
            method: 'POST',
            body: formData
        },
        true
    );
}

export async function post_get(post_handle) {
    return await apiFetch(`posts/${post_handle}`, {
        method: 'GET'
    });
}

export async function post_delete(post_handle) {
    return await apiFetch(`posts/${post_handle}`, {
        method: 'DELETE'
    });
}

export async function likes_get(post_handle, cursor, limit=20) {

    if (cursor != null) {
        var res = await apiFetch(`posts/${post_handle}/liked?limit=${limit}&cursor=` + cursor, {
            method: 'GET'
        });
    } else {
        var res = await apiFetch(`posts/${post_handle}/liked?limit=${limit}`, {
            method: 'GET'
        });
    }

    return await res;
}

export async function like_create(post_handle) {
    return await apiFetch(`posts/${post_handle}/like`, {
        method: 'POST'
    });
}

export async function like_delete(post_handle) {
    return await apiFetch(`posts/${post_handle}/like`, {
        method: 'DELETE'
    });
}

export async function comments_get(post_handle, cursor, limit=20) {

    if (cursor != null) {
        var res = await apiFetch(`posts/${post_handle}/comments?limit=${limit}&cursor=` + cursor, {
            method: 'GET'
        });
    } else {
        var res = await apiFetch(`posts/${post_handle}/comments?limit=${limit}`, {
            method: 'GET'
        });
    }

    return await res;
}

export async function comment_create(post_handle, content) {
    return await apiFetch(`posts/${post_handle}/comment`, {
        method: 'POST',
        body: JSON.stringify({
            "content": content
        })
    });
}

export async function comment_delete(comment_handle) {
    return await apiFetch(`comments/${comment_handle}`, {
        method: 'DELETE'
    });
}

export async function comment_likes_get(comment_handle, cursor, limit=20) {

    if (cursor != null) {
        var res = await apiFetch(`comments/${comment_handle}/liked?limit=${limit}&cursor=` + cursor, {
            method: 'GET'
        });
    } else {
        var res = await apiFetch(`comments/${comment_handle}/liked?limit=${limit}`, {
            method: 'GET'
        });
    }

    return await res;
}

export async function comment_like_create(comment_handle) {
    return await apiFetch(`comments/${comment_handle}/like`, {
        method: 'POST'
    });
}

export async function comment_like_delete(comment_handle) {
    return await apiFetch(`comments/${comment_handle}/like`, {
        method: 'DELETE'
    });
}

export async function get_user_posts(user_handle, cursor, limit=20) {

    if (cursor != null) {
        var res = await apiFetch(`users/${user_handle}/posts?limit=${limit}&cursor=` + cursor, {
            method: 'GET'
        });
    } else {
        var res = await apiFetch(`users/${user_handle}/posts?limit=${limit}`, {
            method: 'GET'
        });
    }

    return await res;
}

export async function get_following_posts(cursor, limit=20) {

    if (cursor != null) {
        var res = await apiFetch(`feed/following?limit=${limit}&cursor=` + cursor, {
            method: 'GET'
        });
    } else {
        var res = await apiFetch(`feed/following?limit=${limit}`, {
            method: 'GET'
        });
    }

    return await res;
}

export async function get_feed(cursor, limit=20) {

    if (cursor != null) {
        var res = await apiFetch(`feed?limit=${limit}&cursor=` + cursor, {
            method: 'GET'
        });
    } else {
        var res = await apiFetch(`feed?limit=${limit}`, {
            method: 'GET'
        });
    }

    return await res;
}

export async function search_users(query) {

    return await apiFetch('search?q=' + query, {
        method: 'GET'
    });

}

export async function get_user_list(cursor) {

    if (cursor != null) {
        var res = await apiFetch('users?cursor=' + cursor, {
            method: 'GET'
        });
    } else {
        var res = await apiFetch('users', {
            method: 'GET'
        });
    }

    return await res;
}
