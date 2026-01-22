
<script>
    
    import { session } from '$lib/stores/session';
    import { get } from 'svelte/store';
    import { onMount } from 'svelte';
    import { post_get } from '$lib/api';
    import { comment_create } from '$lib/api';
    import { comments_get } from '$lib/api';
    import User from './User.svelte';
    import LikeCounter from './LikeCounter.svelte';
    import Comment from './Comment.svelte';

    // dynamic layout
    import { writable } from 'svelte/store';
    const portrait = writable(window.matchMedia("(orientation: portrait)").matches);
    const mql = window.matchMedia("(orientation: portrait)");
    const listener = e => portrait.set(e.matches);
    mql.addEventListener("change", listener);
    // Clean-up if component is destroyed
    import { onDestroy } from 'svelte';
    onDestroy(() => mql.removeEventListener("change", listener));



    let { activity_stack, post }  = $props();

    // let post = $state({});
    let keep_loading = true;
    let cursor = null;
    let comments = $state([]);
    let comment = $state('');

    // async function getPostData() {
    //     post = await post_get(post_handle);
    // }

    async function onReachBottom() {
        if (!keep_loading) return;

        keep_loading = false;
        const data = await comments_get(post.post_handle, cursor);

        if (data.error != null) {
            return;
        }

        cursor = data.cursor
        if (cursor == null || data.comments.length == 0) {
            keep_loading = false;
            return;
        }
        comments = [...comments, ...data.comments];
        keep_loading = true;
    }

    onMount(async () => {
        onReachBottom();
        post = await post_get(post.post_handle);
    });

    let scrollDiv = $state();

    function handleScroll() {
        const { scrollTop, scrollHeight, clientHeight } = scrollDiv;

        if (scrollTop + clientHeight >= scrollHeight - 100) {
            // The user has scrolled to the bottom
            onReachBottom();
        }
    }

    async function handleCommentButton() {
        if (!get(session)) {
            activity_stack.push({type: 'log_in_banner', reason: 'post comments'});
            return;
        }

        const data = await comment_create(post.post_handle, comment);
        comment = '';

        if (data.error != null) {
            return;
        }

        console.log(data);

        comments = [data, ...comments];
        keep_loading = true;
    }

    function handleDeleteButton() {
        activity_stack.push({type: 'delete_post', post: post});
    }

</script>

<style>
    .post {
        position: fixed;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        display: flex;
        flex-direction: column;
        border-style: solid;
        background-color: white;
    }

    @media (orientation: portrait) {
        .post {
            display: flex;
            flex-direction: column;
            aspect-ratio: 1 / 1.5;
            width: 80%;
        }

        img {
            object-fit: contain;
            position: relative;
            aspect-ratio: 1 / 1;
            width: 100%;
        }
    }

    @media (orientation: landscape) {
        .post {
            display: flex;
            flex-direction: row;
            aspect-ratio: 1.75 / 1;
            height: 80%;
        }

        img {
            object-fit: contain;
            position: relative;
            left: 0px;
            height: 100%;
            aspect-ratio: 1 / 1;
        }
    }

    .caption {
        padding: 6px;
        font-size: 1.1rem;
    }

    .reactions {
        display: flex;
        flex-direction: row;
        justify-content: space-between;
        margin: 4px;
    }

    .scrollable_container {
        display: flex;
        flex-direction: column;
        height: 100%;
        width: 100%;
        overflow: scroll;
        background-color: white;
    }

    .delete_button {
        background-color: red;
        color: white;
        width: 80px;
        text-align: center;
        border-radius: 10px;
        user-select: none;
        transition: .1s ease;
    }

    .delete_button:hover {
        background-color: darkred;
        transition: .1s ease;
    }
    
</style>

<div class="post">
    {#if $portrait}
        <div class="scrollable_container" bind:this={scrollDiv} onscroll={handleScroll} >
            <User activity_stack={activity_stack} user={post.author} />
            <div class="caption">{post.caption}</div>
            <img style="user-select: none;" alt="Post content" src={post.photo_url} />
            <div class="reactions">
                <LikeCounter activity_stack={activity_stack} post={post} />
                <span>Posted at {post.timestamp}</span>
                {#await activity_stack[0].us}
                    <span style="opacity: 0;">This is stupid</span>
                {:then value}
                    {#if value.user_handle == post.author.user_handle}
                        <button class="delete_button" onclick={handleDeleteButton}>Delete</button>
                    {:else}
                        <span style="opacity: 0;">This is stupid</span>
                    {/if}
                {:catch}
                    TODO: Add error handling here
                {/await}
            </div>
            <div class="flex flex-row">
                <div class="w-[80px]"></div>
                <textarea rows="1" class="resize-none text-md grow rounded-md border-1 border-gray-500 m-2 p-2" bind:value={comment} onkeypress="{() => {if (window.event.keyCode === 13) handleCommentButton();}}"></textarea>
                <button class="p-6 hover:bg-gray-200 rounded-md" aria-label="Search" onclick={handleCommentButton}>Comment</button>
                <div class="w-[10px]"></div>
            </div>
            {#each comments as comment}
                <Comment activity_stack={activity_stack} comment={comment} comments={comments} />
            {/each}
        </div>
    {:else}
        <img style="user-select: none;" alt="Post content" src={post.photo_url} />
        <div class="scrollable_container" bind:this={scrollDiv} onscroll={handleScroll} >
            <User activity_stack={activity_stack} user={post.author} />
            <div class="caption">{post.caption}</div>
            <div class="reactions">
                <LikeCounter activity_stack={activity_stack} post={post} />
                {#await activity_stack[0].us}
                    <span style="opacity: 0;">This is stupid</span>
                {:then value}
                    {#if value.user_handle == post.author.user_handle}
                        <button class="delete_button" onclick={handleDeleteButton}>Delete</button>
                    {:else}
                        <span style="opacity: 0;">This is stupid</span>
                    {/if}
                {:catch}
                    TODO: Add error handling here
                {/await}
            </div>
            <div class="flex flex-row">
                <div class="w-[80px]"></div>
                <textarea rows="1" class="resize-none text-md grow rounded-md border-1 border-gray-500 m-2 p-2" bind:value={comment} onkeypress="{() => {if (window.event.keyCode === 13) handleCommentButton();}}"></textarea>
                <button class="p-6 hover:bg-gray-200 rounded-md" aria-label="Search" onclick={handleCommentButton}>Comment</button>
                <div class="w-[10px]"></div>
            </div>
            {#each comments as comment}
                <Comment activity_stack={activity_stack} comment={comment} comments={comments} />
            {/each}
        </div>
    {/if}
</div>
