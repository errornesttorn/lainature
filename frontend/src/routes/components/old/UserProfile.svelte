
<script>
    import { get_feed } from '$lib/api';
    import { get_following_posts } from '$lib/api';
    import { get_user_posts } from '$lib/api';
    import PostThumbail from './PostThumbail.svelte';
    import { onMount } from 'svelte';
    import { dragscroll } from '@svelte-put/dragscroll';

    const { type, activity_stack, user_handle } = $props();
    let keep_loading = true;
    let cursor = null;
    let posts = $state([]);

    let scrollDiv;

    function handleScroll() {
        const { scrollTop, scrollHeight, clientHeight } = scrollDiv;

        if (scrollTop + clientHeight >= scrollHeight - 200) {
            // The user has scrolled to the bottom
            onReachBottom();
        }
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
            data = await get_user_posts(user_handle, cursor);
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
    });



</script>

<style>
    .paginated_posts {
        height: 100%;
        width: 100%;
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
        gap: 4px;
        overflow: scroll;
        background-color: white;
        cursor: grab;
        user-select: none;
    }

    .paginated_posts:active {
        cursor: grabbing;
    }

</style>

<div id="paginated_posts" class="paginated_posts" bind:this={scrollDiv} onscroll={handleScroll} use:dragscroll={{ axis: 'both' }} >
    {#each posts as post}
        <PostThumbail activity_stack={activity_stack} post={post} />
    {/each}
</div>
