
<script>

    import { session } from '$lib/stores/session';
    import { get } from 'svelte/store';
    import { get_feed } from '$lib/api';
    import { get_following_posts } from '$lib/api';
    import { get_user_posts } from '$lib/api';
    import { user_get } from '$lib/api';
    import { follow_create } from '$lib/api';
    import { follow_delete } from '$lib/api';
    import { account_update_details } from '$lib/api';
    import PostThumbail from './PostThumbail.svelte';
    import { onMount } from 'svelte';
    import { dragscroll } from '@svelte-put/dragscroll';

    let { activity_stack, type, user } = $props();
    let keep_loading = true;
    let cursor = null;
    let posts = $state([]);

    let update_account_mode = $state(false);
    let new_profile_picture = $state(user ? user.profile_picture_url : null);
    let new_username = $state(user ? user.username : null);
    let new_bio = $state(user ? user.bio : null);
    let fileinput = $state();
    let image;

    function cancelUpdateMode() {
        new_profile_picture = user.profile_picture_url;
        new_username = user.username;
        new_bio = user.bio;
        update_account_mode = false;
    }

    const onFileSelected = (e) => {
        image = e.target.files[0];
        let reader = new FileReader();
        reader.readAsDataURL(image);
        reader.onload = e => {
            new_profile_picture = e.target.result
        };
    };


    let scrollDiv;

    function handleScroll() {
        const { scrollTop, scrollHeight, clientHeight } = scrollDiv;

        if (scrollTop + clientHeight >= scrollHeight - 200) {
            // The user has scrolled to the bottom
            onReachBottom();
        }
    }

    function handleFollowers() {
        activity_stack.push({type: 'users_followers', handle: user.user_handle});
    }

    function handleFollowing() {
        activity_stack.push({type: 'users_following', handle: user.user_handle});
    }

    async function onReachBottom() {
        if (!keep_loading) return;

        keep_loading = false;
        
        let data;
        if (type == 'feed') {
            data = await get_feed(cursor);
        } else if (type == 'following') {
            data = await get_following_posts(cursor);
        } else if (type == 'user_posts') {
            data = await get_user_posts(user.user_handle, cursor);
        }

        if (data.error != null) {
            return;
        }

        cursor = data.cursor

        if (cursor == null || data.posts.length == 0) {
            keep_loading = false;
            return;
        }
        posts = [...posts, ...data.posts];
        keep_loading = true;
    }
    
    onMount(async () => {
        onReachBottom();
        if (type == 'user_posts') {
            user = await user_get(user.user_handle);
        }
    });

    async function handleFollowButton() {
        if (!get(session)) {
            activity_stack.push({type: 'log_in_banner', reason: 'follow users'});
            return;
        }
        if (user.followed) {
            user.followers_count--;
            user.followed = false;
            user = await follow_delete(user.user_handle);
        } else {
            user.followers_count++;
            user.followed = true;
            user = await follow_create(user.user_handle);
        }
    }

    async function handleCommitUpdate() {
        let updated_user = await account_update_details(image, new_username, new_bio);
        if (updated_user.error) {
            activity_stack.push({type: 'error', error: updated_user.error});
            return;
        }
        user = updated_user;
        update_account_mode = false;
    }

</script>

<style>

    .scroll_box {
        height: 100%;
        width: 100%;
        overflow: scroll;
        background-color: white;
    }

    .name_info {
        display: flex;
        align-items: left;
        gap: 1rem;
    }

    .username {
        font-weight: bold;
        font-size: 1.4rem;
    }

    .user_handle {
        color: #A9A9A9;
        font-size: 1.4rem;
    }

    .paginated_posts {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
        gap: 4px;
        user-select: none;
    }

    .user_profile {
        display: flex;
        flex-direction: row;
        height: 330px;
        width: 100%;
        padding: 40px;
        gap: 24px;
    }

    .profile_picture {
        width: 256px;
        height: 256px;
        border-radius: 50%;
        object-fit: cover;
        opacity: 1;
        user-select: none;
    }

    .profile_info {
        display: flex;
        flex-direction: column;
        justify-content: flex-start;
        width: 100%;
    }

    .profile_stats {
        display: flex;
        flex-direction: row;
    }

    .follow_statistics, .follow_statistics_posts {
        display: flex;
        flex-direction: column;
        width: 128px;
        height: 128px;
        border-radius: 16px;
        margin: 10px;
        background-color: gainsboro;
        transition: .1s ease;
        text-align: center;
        justify-content: space-between;
    }

    .follow_statistics:hover {
        transition: .1s ease;
        background-color: darkgray;
    }

    .follow_statistics_number {
        user-select: none;
        font-size: 1.6rem;
    }

    .follow_statistics_description {
        user-select: none;
    }

    .avatar_container {
        display: flex;
        width: 512px;
        height: 256px;
        align-items: flex-start;
    }

    .avatar_container_2 {
        position: relative;
        display: flex;
        flex-direction: row;
    }

    .overlay {
        position: absolute;
        top: 0;
        bottom: 0;
        left: 0;
        right: 0;
        height: 100%;
        width: 100%;
        opacity: 0;
        transition: .1s ease;
        /* background-color: #008CBA; */
    }

    .text {
        font-size: 20px;
        position: absolute;
        top: 50%;
        left: 50%;
        -webkit-transform: translate(-50%, -50%);
        -ms-transform: translate(-50%, -50%);
        transform: translate(-50%, -50%);
        text-align: center;
        background-color: white;
        padding: 6px;
        /* border-style: solid;
        border-width: 1px; */
        border-radius: 5px;
    }

    .avatar_container_2:hover .overlay {
        opacity: 1;
    }

    .avatar {
        opacity: 1;
        transition: .1s ease;
        width: 256px;
        height: 256px;
        border-radius: 50%;
        opacity: 1;
        user-select: none;
        opacity: 0.5;
        transition: .1s ease;
        border-radius: 10%;
    }

    .avatar_container_2:hover .avatar {
        opacity: 0.5;
        transition: .1s ease;
        border-radius: 10%;
    }

    @media (max-width: 500px) {
        
        .paginated_posts {
            grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
        }

        .user_profile {
            zoom: 0.5;
        }

        /* .user_profile {
            padding: 4px;
            gap: 4px;
        }

        .profile_picture {
            width: 128px;
            height: 128px;
        }

        .follow_statistics, .follow_statistics_posts {
            width: 64px;
            height: 64px;
            border-radius: 8px;
            margin: 4px;
        } */
    }

</style>



<div class="scroll_box" bind:this={scrollDiv} onscroll={handleScroll} >
    {#if type == 'user_posts'}
        <div class="user_profile">
            
            {#if update_account_mode}
                <button class="avatar_container" onclick={()=>{fileinput.click();}}><div class="avatar_container_2">
                    <img class="avatar" src="{new_profile_picture}" alt="Upload"/>
                    <div class="overlay">
                        <div class="text">Select an image</div>
                    </div>
                </div></button>
                <input style="display:none" type="file" accept=".jpg, .jpeg, .png, .webp" onchange={(e)=>onFileSelected(e)} bind:this={fileinput} >
            {:else}
                <img class="profile_picture" alt="User thumbnail" src={user.profile_picture_url} />
            {/if}

            <div class="profile_info">

                <div class="name_info" style="align-items: center">
                    {#if update_account_mode}
                        <textarea rows="1" class="resize-none text-md grow rounded-md border-1 border-gray-500 m-2 p-2" bind:value={new_username}></textarea>
                    {:else}
                        <div class="username">{user.username}</div>
                    {/if}
                    <div class="user_handle">@{user.user_handle}</div>
                    {#await activity_stack[0].us}
                        <span style="opacity: 0;">This is stupid</span>
                    {:then value}
                        {#if value.user_handle != user.user_handle && !user.followed}
                            <button class="flex flex-col bg-blue-300 h-fit hover:underline p-4 rounded-2xl" onclick={handleFollowButton}>Follow</button>
                        {:else if value.user_handle != user.user_handle && user.followed}
                            <button class="flex flex-col bg-red-300 h-fit hover:underline p-4 rounded-2xl" onclick={handleFollowButton}>Unfollow</button>
                        {:else}
                            <span style="opacity: 0;">This is stupid</span>
                        {/if}
                    {:catch}
                        TODO: Add error handling here
                    {/await}
                </div>

                <div class="profile_stats">
                    <div class="follow_statistics_posts">
                        <div class="follow_statistics_description" style="opacity: 0;">This is stupid</div>
                        <div class="follow_statistics_number">{user.posts_count}</div>
                        <div class="follow_statistics_description">Posts</div>
                    </div>
                    <button class="follow_statistics" onclick={handleFollowers}>
                        <div class="follow_statistics_description" style="opacity: 0;">This is stupid</div>
                        <div class="follow_statistics_number">{user.followers_count}</div>
                        <div class="follow_statistics_description">Followers</div>
                    </button>
                    <button class="follow_statistics" onclick={handleFollowing}>
                        <div class="follow_statistics_description" style="opacity: 0;">This is stupid</div>
                        <div class="follow_statistics_number">{user.following_count}</div>
                        <div class="follow_statistics_description">Following</div>
                    </button>
                </div>
                {#if update_account_mode}
                    <textarea class="resize-none text-md grow rounded-md border-1 border-gray-500 m-2 p-2" bind:value={new_bio}></textarea>
                {:else}
                    <p>{user.bio}</p>
                {/if}
            </div>

            <!-- TODO: Add formatting -->
            {#await activity_stack[0].us}
                <span style="opacity: 0;">This is stupid</span>
            {:then value}
                {#if value.user_handle == user.user_handle && !update_account_mode}
                    <div>
                        <button class="flex flex-col bg-blue-300 h-fit hover:underline p-4 rounded-2xl" onclick={() => {update_account_mode = true;}}>Edit</button>
                    </div>
                {:else if value.user_handle == user.user_handle && update_account_mode}
                    <button class="flex flex-col bg-gray-300 h-fit hover:underline p-4 rounded-2xl" onclick={cancelUpdateMode}>Cancel</button>
                    <button class="flex flex-col bg-green-300 h-fit hover:underline p-4 rounded-2xl" onclick={handleCommitUpdate}>Update</button>
                {:else}
                    <span style="opacity: 0;">This is stupid</span>
                {/if}
            {:catch}
                TODO: Add error handling here
            {/await}

        </div>
    {/if}
    <div id="paginated_posts" class="paginated_posts" >
        {#each posts as post}
            <PostThumbail activity_stack={activity_stack} post={post} />
        {/each}
    </div>
</div>
