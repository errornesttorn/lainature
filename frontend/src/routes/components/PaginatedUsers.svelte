
<script>
    import User from './User.svelte';
    import { following_get } from '$lib/api';
    import { followers_get } from '$lib/api';
    import { likes_get } from '$lib/api';
    import { comment_likes_get } from '$lib/api';
    import { onMount } from 'svelte';

    const { activity_stack, type, handle} = $props();

    let keep_loading = true;
    let cursor = null;
    let users = $state([]);

    let scrollDiv;

    function handleScroll() {
        const { scrollTop, scrollHeight, clientHeight } = scrollDiv;

        if (scrollTop + clientHeight >= scrollHeight - 100) {
            // The user has scrolled to the bottom
            onReachBottom();
        }
    }

    async function onReachBottom() {
        if (!keep_loading) return;

        keep_loading = false;

        if (type == 'users_following') {
            var data = await following_get(handle, cursor);
        } else if (type == 'users_followers') {
            var data = await followers_get(handle, cursor);
        } else if (type == 'users_post_liked') {
            var data = await likes_get(handle, cursor);
        } else if (type == 'users_comment_liked') {
            var data = await comment_likes_get(handle, cursor);
        } else {
            return;
        }

        if (data.error != null) {
            return;
        }

        cursor = data.cursor
        if (cursor == null || data.users.length == 0) {
            keep_loading = false;
            return;
        }
        users = [...users, ...data.users];
        keep_loading = true;
    }
    
    onMount(async () => {
        onReachBottom();
    });

</script>

<style>
    .paginated_users_container {
        position: fixed;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        display: flex;
        flex-direction: column;
        border-style: solid;
        height: 800px;
        width: 800px;
        background-color: white;
    }

    .pagination_text_container {
        height: 100px;
        display: flex;
        flex-direction: column;
    }

    .paginated_users {
        height: 700px;
        overflow: scroll;
    }

    @media (max-width: 500px) {
        .paginated_users_container {
            height: 700px;
            width: 400px;
        }

        .pagination_text_container {
            height: 100px;
        }

        .paginated_users {
            height: 600px;
        }
    }

    .pagination_text {
        padding: 20px;
        font-size: 1.5rem;
        font-weight: bold;
    }

    .no_users_info {
        color: gray;
        padding: 20px;
    }

</style>


<div class="paginated_users_container">
    <div class="pagination_text_container">
        <div class="pagination_text">
            {#if type == 'users_following'}
                {handle} follows
            {:else if type == 'users_followers'}
                Following {handle}
            {:else if type == 'users_post_liked'}
                Users who liked the post
            {:else if type == 'users_comment_liked'}
                Users who liked the comment
            {/if}
        </div>
    </div>
    <div id="paginated_users" class="paginated_users" bind:this={scrollDiv} onscroll={handleScroll}>
        {#if users.length == 0}
            {#if type == 'users_following'}
                <div class="no_users_info">{handle} follows noone</div>
            {:else if type == 'users_followers'}
                <div class="no_users_info">Noone follows {handle}</div>
            {:else if type == 'users_post_liked'}
                <div class="no_users_info">Noone liked the post</div>
            {:else if type == 'users_comment_liked'}
                <div class="no_users_info">Noone liked the comment</div>
            {/if}
        {/if}
        {#each users as user}
            <User activity_stack={activity_stack} user={user}/>
        {/each}
    </div>
</div>
