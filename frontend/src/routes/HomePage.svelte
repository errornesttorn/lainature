
<script>

    import { session } from '$lib/stores/session';
    import { goto } from '$app/navigation';
    import { base } from '$app/paths';
    import { onMount } from 'svelte';
    import { get } from 'svelte/store';
    import { logout } from '$lib/api';
    import { me_get } from '$lib/api';
    import { comment_delete } from '$lib/api';
    import { post_delete } from '$lib/api';
    import { page } from '$app/stores';
    import User from './components/User.svelte';
    import Post from './components/Post.svelte';
    import NewPost from './components/NewPost.svelte';
    import PaginatedUsers from './components/PaginatedUsers.svelte';
    import PaginatedPosts from './components/PaginatedPosts.svelte';
    import Search from './components/Search.svelte';
	import icon_explore from '$lib/assets/explore.png';
	import icon_home from '$lib/assets/home.png';
	import icon_add from '$lib/assets/add.png';
	import icon_search from '$lib/assets/search.png';
	import icon_user from '$lib/assets/user.png';
	import icon_logout from '$lib/assets/logout.png';
	import icon_kanji from '$lib/assets/kanji.png';
	import add_desktop from '$lib/assets/add_desktop.png';

    // Array Remove - By John Resig (MIT Licensed)
    Array.prototype.remove = function(from, to) {
        var rest = this.slice((to || from) + 1 || this.length);
        this.length = from < 0 ? this.length + from : from;
        return this.push.apply(this, rest);
    };

    // dynamic layout
    // import { writable } from 'svelte/store';
    // const px1500 = writable(window.matchMedia("(max-width: 1500px)").matches);
    // const mql = window.matchMedia("(max-width: 1500px)");
    // const listener = e => px1500.set(e.matches);
    // mql.addEventListener("change", listener);
    // // Clean-up if component is destroyed
    // import { onDestroy } from 'svelte';
    // onDestroy(() => mql.removeEventListener("change", listener));
    import { writable } from 'svelte/store';
    import { browser } from '$app/environment';
    import { onDestroy } from 'svelte';

    const width_1000_1500 = writable(false);
    if (browser) {
        const mql = window.matchMedia("(min-width: 1000px) and (max-width: 1500px)");
        width_1000_1500.set(mql.matches);
        const listener = e => width_1000_1500.set(e.matches);
        mql.addEventListener("change", listener);
        onDestroy(() => mql.removeEventListener("change", listener));
    }
    const width_500_1000 = writable(false);
    if (browser) {
        const mql = window.matchMedia("(min-width: 500px) and (max-width: 1000px)");
        width_500_1000.set(mql.matches);
        const listener = e => width_500_1000.set(e.matches);
        mql.addEventListener("change", listener);
        onDestroy(() => mql.removeEventListener("change", listener));
    }

    const width_below500 = writable(false);
    if (browser) {
        const mql = window.matchMedia("(max-width: 500px)");
        width_below500.set(mql.matches);
        const listener = e => width_below500.set(e.matches);
        mql.addEventListener("change", listener);
        onDestroy(() => mql.removeEventListener("change", listener));
    }

    // ----------------- activity_stack -----------------

    let activity_stack = $state([{type: 'feed'}]);
    activity_stack[0].us = new Promise(() => {});
    let us = $derived(activity_stack[0].us);

    let last_background_layer = $derived((function() {
        let index = activity_stack.length - 1;
        while (index >= 0) {
            if (['feed', 'following', 'user_posts', 'search'].includes(activity_stack[index].type)) {
                return activity_stack[index];
            }
            index--;
        }
        return null;
    })());
    let last_post_layer = $derived((function() {
        let index = activity_stack.length - 1;
        while (index >= 0) {
            if (['feed', 'following', 'user_posts', 'search'].includes(activity_stack[index].type)) {
                return null;
            }
            if (['post', 'new_post'].includes(activity_stack[index].type)) {
                return activity_stack[index];
            }
            index--;
        }
        return null;
    })());
    let last_paginated_users_layer = $derived((function() {
        let index = activity_stack.length - 1;
        while (index >= 0) {
            if (['feed', 'following', 'user_posts', 'search'].includes(activity_stack[index].type)) {
                return null;
            }
            if (['post', 'new_post'].includes(activity_stack[index].type)) {
                return null;
            }
            if (['users_following', 'users_followers', 'users_post_liked', 'users_comment_liked', 'delete_comment', 'delete_post', 'log_in_banner', 'error'].includes(activity_stack[index].type)) {
                return activity_stack[index];
            }
            index--;
        }
        return null;
    })());

    let { activity } = $props();
    
    onMount(() => {
        const currentSession = get(session);
        if (currentSession) {
            updateOurUsername();
        }
        
        if (activity != null) {
            activity_stack.push(activity);
            console.log(activity_stack);
        } else {
            history.pushState(null, '', base+`/`);
        }

        const handlePopState = (event) => {
            console.log('Popstate event triggered!');
            console.log('Current URL:', window.location.pathname);
            
            // if user triggers the back action we will first check if the destination is in the activity stack and if so we will throw it on top again
            // we don't care about activities' order on the stack and user's history api will take care about about that
            
            // parsing the destination. This could either be a home page, a following page, a user or a post
            const destination = window.location.pathname.slice(base.length);
            const dummy_url = new URL(`https://example.com${window.location.search}`);
            console.log("Dummy url:" + dummy_url);
            let destination_handle;
            let destination_type;
            if (destination.length == 1) { // feed case
                destination_type = 'feed';
            } else if (destination.charAt(1) == 'f') { // page for following's posts case
                destination_type = 'following';
            } else if (destination.charAt(1) == 'u') { // user case
                destination_type = 'user_posts';
                destination_handle = destination.slice(3);
            } else if (destination.charAt(1) == 'p') { // post case
                destination_type = 'post';
                destination_handle = destination.slice(3);
            } else if (destination.charAt(1) == 's') { // search case
                destination_type = 'search';
                destination_handle = dummy_url.searchParams.get('q');
            } else { // invalid urls will be ignored
                return;
            }

            // searching if present in the activity stack and if so duplpicate
            let index = activity_stack.length - 1;
            for (;index >= 0; index--) {
                if (destination_type != activity_stack[index].type) continue;
                if (destination_type == 'feed' || destination_type == 'following') break;
                if (destination_type == 'search' && activity_stack[index].query_init == destination_handle) break; 
                if (destination_type == 'user_posts' && activity_stack[index].user.user_handle == destination_handle) break; 
                if (destination_type == 'post' && activity_stack[index].post.post_handle == destination_handle) break; 
            }
            if (index == -1) return;
            activity_stack.push(activity_stack[index]);
            console.log(destination_handle);
            
        };
        window.addEventListener('popstate', handlePopState);
        return () => {
            window.removeEventListener('popstate', handlePopState);
        };

    });

    let are_you_sure_you_want_to_log_out = $state(false);

    async function updateOurUsername() {
        activity_stack[0].us = await me_get();
    }

    async function handleFeed() {
        history.pushState(null, '', base+`/`);
        activity_stack.push({type: 'feed'});
    }

    async function handleFollowing() {
        if (!get(session)) {
            activity_stack.push({type: 'log_in_banner', reason: 'display your follow feed'});
            return;
        }
        history.pushState(null, '', base+`/following`);
        activity_stack.push({type: 'following'});
    }

    async function handleNewPost() {
        if (!get(session)) {
            activity_stack.push({type: 'log_in_banner', reason: 'upload images'});
            return;
        }
        activity_stack.push({type: 'new_post'});
    }

    async function handleSearch() {
        history.pushState(null, '', base+`/search`);
        activity_stack.push({type: 'search', query_init: null});
    }

    async function handleMyProfile() {
        if (!get(session)) {
            activity_stack.push({type: 'log_in_banner', reason: 'display your profile'});
            return;
        }
        history.pushState(null, '', base+`/u/${us.user_handle}`);
        activity_stack.push({type: 'user_posts', user: us});
    }

    function popPostOverlay() {
        if (activity_stack[activity_stack.length - 1].type == 'post') {
            if (last_background_layer.type == 'feed') {
                history.pushState(null, '', base+`/`);
                activity_stack.push(last_background_layer);
            } else if (last_background_layer.type == 'following') {
                history.pushState(null, '', base+`/following`);
                activity_stack.push(last_background_layer);
            } else if (last_background_layer.type == 'user_posts') {
                history.pushState(null, '', base+`/u/${last_background_layer.user.user_handle}`);
                activity_stack.push(last_background_layer);
            }
            // activity_stack.pop();
        }
        //     // history.pushState(null, '', `/`);
        // }
        // history.back();
    }

    function popUsersOverlay() {
        if (['users_following', 'users_followers', 'users_post_liked', 'users_comment_liked'].includes(activity_stack[activity_stack.length - 1].type)) {
            activity_stack.pop();
        }
    }

    function handleDeleteComment() {
        comment_delete(last_paginated_users_layer.comment.comment_handle);
        for (let i = 0; i < last_paginated_users_layer.comments.length; i++) {
            if (last_paginated_users_layer.comment.comment_handle == last_paginated_users_layer.comments[i].comment_handle) {
                last_paginated_users_layer.comments.remove(i);
            }
        }
        activity_stack.pop();
    }

    function handleDeletePost() {
        post_delete(last_paginated_users_layer.post.post_handle);
        activity_stack.pop(); // deletes the are you sure message
        history.back(); // reverts to the last_background_layer, also pops history
        setTimeout(() => handleSearch(), 500); // search is a last_background_layer guaranteed not to be the source of post activity
        // we need it to force a refresh on last_background_layer that lead to the post
        setTimeout(() => history.back(), 1000); // this additionally purges the deleted post url from the history so the user can't go back to it by pressing the back button
    }

</script>

<style>

    button {
        height: 100%;
        width: 100%;
    }

    .footer {
        display: flex;
    }

    @media (min-width: 1500px) {
        .app {
            display: flex;
            flex-direction: row;
        }

        .header {
            display: flex;
            width: 300px;
            flex-direction: column;
        }

        .footer {
            width: 300px;
        }

        .paginated_posts_container {
            position: relative;
            width: calc(100vw - 600px);
            height: calc(100vh - 30px);
        }
    }

    @media (min-width: 500px) and (max-width: 1500px) {
        .app {
            display: flex;
            flex-direction: column;
            align-items: center;
        }

        .header {
            display: grid;
            grid-template-columns: repeat(7, 1fr);
            /* display: flex;
            justify-content: space-around; */
            height: 160px;
            flex-direction: row;
        }

        .footer {
            height: 50px;
        }

        .paginated_posts_container {
            position: relative;
            width: 100%;
            height: calc(100vh - 230px);
        }
    }

    @media (max-width: 500px) {
        .app {
            display: flex;
            flex-direction: column-reverse;
            align-items: center;
        }

        .header {
            display: grid;
            grid-template-columns: repeat(7, 1fr);
            /* display: flex;
            justify-content: space-around; */
            height: 80px;
            flex-direction: row;
        }

        .footer {
            height: 0px;
        }

        .paginated_posts_container {
            position: relative;
            width: 100%;
            height: calc(100vh - 80px);
        }
    }

    .menu_button, .menu_button_logout, .menu_button_logo {
        all: unset;
        display: flex;
        flex-grow: 1;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        background-color: transparent;
        border-radius: 15%;
        padding: 10px;
        margin: 10px;
        transition: .1s ease;
    }

    .menu_button:hover {
        transition: .1s ease;
        background-color: lightgray;
    }

    .menu_button_logout:hover {
        transition: .1s ease;
        background-color: #FF6666;
    }

    .trigger_overlay {
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background-color: rgba(0, 0, 0, 0.5);
    }

    .menu_icon_text {
        font-size: 1.4rem;
        user-select: none;
    }

    .menu_icon {
        object-fit: contain;
        width: 80%;
        user-select: none;
    }

    .side_menu_button, .side_menu_button_logout, .side_menu_button_login, .side_menu_button_logo {
        all: unset;
        display: flex;
        flex-direction: row;
        transition: .1s ease;
        border-radius: 10px;
        margin: 5px;
    }

    .menu_button_phone, .menu_button_phone_logout, .menu_button_phone_login, .menu_button_phone_logo {
        all: unset;
        display: flex;
        flex-direction: row;
        transition: .1s ease;
        justify-content: center;
    }

    .side_menu_button:hover, .menu_button_phone:hover {
        transition: .1s ease;
        background-color: lightgray;
    }

    .side_menu_button_logout:hover, .menu_button_phone_logout:hover {
        transition: .1s ease;
        background-color: #FF6666;
    }

    .side_menu_button_login:hover, .menu_button_phone_login:hover {
        transition: .1s ease;
        background-color: #6666FF;
    }

    .side_menu_text {
        font-size: 1.6rem;
        user-select: none;
        padding: 10px;
    }

    .side_menu_icon {
        height: 40px;
        width: 40px;
        padding: 0px;
        margin: 10px;
        margin-right: 5px;
        user-select: none;
    }

</style>

<svelte:head>
    <title>レイン画</title>
    <!-- <title>撮猟家</title> -->
	<!-- <title>Schnappschussjäger</title> -->
	<meta name="robots" content="noindex nofollow" />
</svelte:head>

<div class="app">

    {#if $width_1000_1500}
        <div class="header">
            <button class="menu_button_logo" style="padding: 0px; margin: 0px;" onclick={handleFeed}><img class="menu_icon" alt="Go to feed icon" src={icon_kanji}/></button>
            <button class="menu_button" onclick={handleFeed}><div class="menu_icon_text">Feed</div><img class="menu_icon" alt="Go to feed icon" src={icon_explore}/></button>
            <button class="menu_button" onclick={handleFollowing}><div class="menu_icon_text">Following</div><img class="menu_icon" alt="Go to following icon" src={icon_home}/></button>
            <button class="menu_button" onclick={handleNewPost}><div class="menu_icon_text">New post</div><img class="menu_icon" style="width: 70%;" alt="Create a post icon" src={icon_add}/></button>
            <button class="menu_button" onclick={handleSearch}><div class="menu_icon_text">Search</div><img class="menu_icon" alt="Search icon" src={icon_search}/></button>
            <button class="menu_button" onclick={handleMyProfile}><div class="menu_icon_text">Profile</div><img class="menu_icon" alt="Go to your profile icon" src={icon_user}/></button>
            {#await activity_stack[0].us}
                <button class="menu_button_login" onclick={() => {goto(`${base}/login`);}}><div class="menu_icon_text">Log in</div><img class="menu_icon" alt="Log out icon" src={icon_logout}/></button>
            {:then value}
                <button class="menu_button_logout" onclick={() => {are_you_sure_you_want_to_log_out = true;}}><div class="menu_icon_text">Log out</div><img class="menu_icon" alt="Log out icon" src={icon_logout}/></button>
            {:catch}
                TODO: Add error handling here
            {/await}
        </div>
    {:else if $width_500_1000}
        <div class="header">
            <button class="menu_button_logo" style="padding: 0px; margin: 0px;" onclick={handleFeed}><img class="menu_icon" alt="Go to feed icon" src={icon_kanji}/></button>
            <button class="menu_button" onclick={handleFeed}><img class="menu_icon" alt="Go to feed icon" src={icon_explore}/></button>
            <button class="menu_button" onclick={handleFollowing}><img class="menu_icon" alt="Go to following icon" src={icon_home}/></button>
            <button class="menu_button" onclick={handleNewPost}><img class="menu_icon" style="width: 70%;" alt="Create a post icon" src={icon_add}/></button>
            <button class="menu_button" onclick={handleSearch}><img class="menu_icon" alt="Search icon" src={icon_search}/></button>
            <button class="menu_button" onclick={handleMyProfile}><img class="menu_icon" alt="Go to your profile icon" src={icon_user}/></button>
            {#await activity_stack[0].us}
                <button class="menu_button_login" onclick={() => {goto(`${base}/login`);}}><img class="menu_icon" alt="Log out icon" src={icon_logout}/></button>
            {:then value}
                <button class="menu_button_logout" onclick={() => {are_you_sure_you_want_to_log_out = true;}}><img class="menu_icon" alt="Log out icon" src={icon_logout}/></button>
            {:catch}
                TODO: Add error handling here
            {/await}
        </div>
    {:else if $width_below500}
        <div class="header">
            <button class="menu_button_phone_logo" style="padding: 0px; margin: 0px;" onclick={handleFeed}><img class="menu_icon" alt="Go to feed icon" src={icon_kanji}/></button>
            <button class="menu_button_phone" onclick={handleFeed}><img class="menu_icon" alt="Go to feed icon" src={icon_explore}/></button>
            <button class="menu_button_phone" onclick={handleFollowing}><img class="menu_icon" alt="Go to following icon" src={icon_home}/></button>
            <button class="menu_button_phone" onclick={handleNewPost}><img class="menu_icon" style="width: 70%;" alt="Create a post icon" src={icon_add}/></button>
            <button class="menu_button_phone" onclick={handleSearch}><img class="menu_icon" alt="Search icon" src={icon_search}/></button>
            <button class="menu_button_phone" onclick={handleMyProfile}><img class="menu_icon" alt="Go to your profile icon" src={icon_user}/></button>
            {#await activity_stack[0].us}
                <button class="menu_button_phone_login" onclick={() => {goto(`${base}/login`);}}><img class="menu_icon" alt="Log out icon" src={icon_logout}/></button>
            {:then value}
                <button class="menu_button_phone_logout" onclick={() => {are_you_sure_you_want_to_log_out = true;}}><img class="menu_icon" alt="Log out icon" src={icon_logout}/></button>
            {:catch}
                TODO: Add error handling here
            {/await}
        </div>
    {:else}
        <div class="header">
            <button class="side_menu_button_logo" onclick={handleFeed}><div class="side_menu_text"><img class="menu_icon" style="width: 50%;" alt="Go to feed icon" src={icon_kanji}/></div></button>
            <button class="side_menu_button" onclick={handleFeed}><img class="side_menu_icon" alt="Go to feed icon" src={icon_explore}/><div class="side_menu_text">Feed</div></button>
            <button class="side_menu_button" onclick={handleFollowing}><img class="side_menu_icon" alt="Go to following icon" src={icon_home}/><div class="side_menu_text">Following</div></button>
            <button class="side_menu_button" onclick={handleNewPost}><img class="side_menu_icon" alt="Create a post icon" src={add_desktop}/><div class="side_menu_text">New post</div></button>
            <button class="side_menu_button" onclick={handleSearch}><img class="side_menu_icon" alt="Search icon" src={icon_search}/><div class="side_menu_text">Search</div></button>
            <button class="side_menu_button" onclick={handleMyProfile}><img class="side_menu_icon" alt="Go to your profile icon" src={icon_user}/><div class="side_menu_text">Profile</div></button>
            {#await activity_stack[0].us}
                <button class="side_menu_button_login" onclick={() => {goto(`${base}/login`);}}><img class="side_menu_icon" alt="Log out icon" src={icon_logout}/><div class="side_menu_text">Log in</div></button>
            {:then value}
                <button class="side_menu_button_logout" onclick={() => {are_you_sure_you_want_to_log_out = true;}}><img class="side_menu_icon" alt="Log out icon" src={icon_logout}/><div class="side_menu_text">Log out</div></button>
            {:catch}
                TODO: Add error handling here
            {/await}
        </div>
    {/if}

    <div class="paginated_posts_container">
        {#key last_background_layer}
            {#if last_background_layer.type == 'feed'}
                <PaginatedPosts type="feed" activity_stack={activity_stack}/>
            {:else if last_background_layer.type == 'following'}
                <PaginatedPosts type="following" activity_stack={activity_stack}/>
            {:else if last_background_layer.type == 'user_posts'}
                <PaginatedPosts type="user_posts" activity_stack={activity_stack} user={last_background_layer.user}/>
            {:else if last_background_layer.type == 'search'}
                {#key last_background_layer}
                    <Search activity_stack={activity_stack} query_init={last_background_layer.query_init}/>
                {/key}
            {:else}
                Unknown last_background_layer. This should never happen. last_background_layer.type is: {last_background_layer.type}
            {/if}
        {/key}
    </div>

    <button class="footer" onclick={popPostOverlay}>
        <!-- last_background_layer: {last_background_layer.type}<br/>
        {#if last_post_layer && ['post'].includes(last_post_layer.type)}
            last_post_layer: {last_post_layer.post.post_handle}<br/>
        {/if}
        {#each activity_stack as activity}
            {activity.type}
            {#if activity.type == 'post'}
                : {activity.post.post_handle}
            {/if}
            <br/>
        {/each} -->
    </button>

    {#if last_post_layer && ['post'].includes(last_post_layer.type)}
        <button class="trigger_overlay" aria-label="Cancel selecting post" onclick={popPostOverlay}></button>
        <Post activity_stack={activity_stack} post={last_post_layer.post}/>
    {/if}

    {#if last_post_layer && ['new_post'].includes(last_post_layer.type)}
        <button class="trigger_overlay" aria-label="Cancel selecting post" onclick={() => {activity_stack.pop();}}></button>
        <NewPost activity_stack={activity_stack}/>
    {/if}

    {#if last_paginated_users_layer && ['users_following', 'users_followers', 'users_post_liked', 'users_comment_liked'].includes(last_paginated_users_layer.type)}
        <button class="trigger_overlay" aria-label="Cancel user list" onclick={popUsersOverlay}></button>
        <PaginatedUsers activity_stack={activity_stack} type={last_paginated_users_layer.type} handle={last_paginated_users_layer.handle}/>
    {/if}

    {#if last_paginated_users_layer && ['delete_comment'].includes(last_paginated_users_layer.type)}
        <button class="trigger_overlay" aria-label="Cancel delete comment" onclick={() => {activity_stack.pop();}}></button>
        <div class="fixed top-1/2 left-1/2 h-[200px] w-[600px] transform -translate-x-1/2 -translate-y-1/2 bg-zinc-900 rounded-4xl p-[32px] flex flex-col justify-around items-center">
            <div class="text-white p-[6px] text-2xl">Are you sure you want to delete the comment?</div>
            <div class="w-full flex flex-row justify-items-stretch gap-6">
                <button onclick={() => {activity_stack.pop();}} class="rounded-2xl bg-zinc-700 hover:bg-zinc-600 p-[6px] text-white text-xl">Cancel</button>
                <button onclick={handleDeleteComment} class="rounded-2xl bg-red-600 hover:bg-red-500 p-[6px] text-white text-xl">Yes</button>
            </div>
        </div>
    {/if}

    {#if last_paginated_users_layer && ['delete_post'].includes(last_paginated_users_layer.type)}
        <button class="trigger_overlay" aria-label="Cancel delete post" onclick={() => {activity_stack.pop();}}></button>
        <div class="fixed top-1/2 left-1/2 h-[200px] w-[600px] transform -translate-x-1/2 -translate-y-1/2 bg-zinc-900 rounded-4xl p-[32px] flex flex-col justify-around items-center">
            <div class="text-white p-[6px] text-2xl">Are you sure you want to delete the post?</div>
            <div class="w-full flex flex-row justify-items-stretch gap-6">
                <button onclick={() => {activity_stack.pop();}} class="rounded-2xl bg-zinc-700 hover:bg-zinc-600 p-[6px] text-white text-xl">Cancel</button>
                <button onclick={handleDeletePost} class="rounded-2xl bg-red-600 hover:bg-red-500 p-[6px] text-white text-xl">Yes</button>
            </div>
        </div>
    {/if}

    {#if last_paginated_users_layer && ['log_in_banner'].includes(last_paginated_users_layer.type)}
        <button class="trigger_overlay" aria-label="Log in to perform the action" onclick={() => {activity_stack.pop();}}></button>
        <div class="fixed top-1/2 left-1/2 h-[200px] w-[600px] transform -translate-x-1/2 -translate-y-1/2 bg-zinc-900 rounded-4xl p-[32px] flex flex-col justify-around items-center">
            <div class="text-white p-[6px] text-2xl">You need to log in to {last_paginated_users_layer.reason}</div>
            <div class="w-full flex flex-row justify-items-stretch gap-6">
                <button onclick={() => {activity_stack.pop();}} class="rounded-2xl bg-zinc-700 hover:bg-zinc-600 p-[6px] text-white text-xl">Cancel</button>
                <button onclick={() => {goto(`${base}/login`);}} class="rounded-2xl bg-blue-600 hover:bg-blue-500 p-[6px] text-white text-xl">Log in</button>
            </div>
        </div>
    {/if}

    {#if last_paginated_users_layer && ['error'].includes(last_paginated_users_layer.type)}
        <button class="trigger_overlay" aria-label="Error happened" onclick={() => {activity_stack.pop();}}></button>
        <div class="fixed top-1/2 left-1/2 h-[200px] w-[600px] transform -translate-x-1/2 -translate-y-1/2 bg-zinc-900 rounded-4xl p-[32px] flex flex-col justify-around items-center">
            <div class="text-white p-[6px] text-2xl">An error occured: {last_paginated_users_layer.error}</div>
            <div class="w-full flex flex-row justify-items-stretch gap-6">
                <button onclick={() => {activity_stack.pop();}} class="rounded-2xl bg-zinc-700 hover:bg-zinc-600 p-[6px] text-white text-xl">Ignore</button>
            </div>
        </div>
    {/if}

    {#if are_you_sure_you_want_to_log_out}
        <button class="trigger_overlay" aria-label="Cancel logginging out" onclick={() => {are_you_sure_you_want_to_log_out = false;}}></button>
        <div class="fixed top-1/2 left-1/2 h-[200px] w-[500px] transform -translate-x-1/2 -translate-y-1/2 bg-zinc-900 rounded-4xl p-[32px] flex flex-col justify-around items-center">
            <div class="text-white p-[6px] text-2xl">Are you sure you want to log out?</div>
            <div class="w-full flex flex-row justify-items-stretch gap-6">
                <button onclick={() => {are_you_sure_you_want_to_log_out = false;}} class="rounded-2xl bg-zinc-700 hover:bg-zinc-600 p-[6px] text-white text-xl">Cancel</button>
                <button onclick={logout} class="rounded-2xl bg-red-600 hover:bg-red-500 p-[6px] text-white text-xl">Yes</button>
            </div>
        </div>
    {/if}

</div>
