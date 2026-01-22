
<script>

    import { session } from '$lib/stores/session';
    import { get } from 'svelte/store';
    import { like_delete } from '$lib/api';
    import { like_create } from '$lib/api';
    import { comment_like_delete } from '$lib/api';
    import { comment_like_create } from '$lib/api';

    let { activity_stack, post, comment } = $props();

    async function handlePostClick() {
        if (!get(session)) {
            activity_stack.push({type: 'log_in_banner', reason: 'like posts'});
            return;
        }
        if (post.liked) {
            post.likes_count--;
            post.liked = false;
            post = await like_delete(post.post_handle);
        } else {
            post.likes_count++;
            post.liked = true;
            post = await like_create(post.post_handle);
        }
    }

    async function handleCommentClick() {
        if (!get(session)) {
            activity_stack.push({type: 'log_in_banner', reason: 'like comments'});
            return;
        }
        if (comment.liked) {
            comment.likes_count--;
            comment.liked = false;
            comment = await comment_like_delete(comment.comment_handle);
        } else {
            comment.likes_count++;
            comment.liked = true;
            comment = await comment_like_create(comment.comment_handle);
        }
    }

    function handlePostUsers() {
        activity_stack.push({type: 'users_post_liked', handle: post.post_handle});
    }

    function handleCommentUsers() {
        activity_stack.push({type: 'users_comment_liked', handle: comment.comment_handle});
    }

</script>

<style>
    .like_counter {
        display: flex;
        flex-direction: row;
    }

    .liked,
    .notliked {
        position: relative;
        color: white;
        background-color: black;
        border-radius: 10px;
        display: flex;
        flex-direction: row;
        justify-content: center;
        width: 80px;
        user-select: none;
    }

    .liked {
        background-color: orange;
    }

    .notliked {
        background-color: black;
    }

    .list_text {
        position: relative;
        padding-left: 10px;
        padding-right: 10px;
        color: dimgray;
        user-select: none;
        transition: .1s ease;
    }

    .list_text:hover {
        color: white;
        border-radius: 5px;
        text-decoration: underline;
        background-color: gray;
        transition: .1s ease;
    }

    .like_hitreg {
        position: absolute;
        top: 0;
        left: 0;
        transform: translate(0%, -15%);
        height: 60px;
        width: 80px;
        background-color: aqua;
        opacity: 0.0;
    }

    .like_text_hitreg {
        position: absolute;
        top: 0;
        left: 0;
        transform: translate(0%, -30%);
        height: 50px;
        width: 50px;
        background-color: blueviolet;
        opacity: 0.0;
    }

</style>

{#if post}
    <div class="like_counter">
        {#if post.liked}
            <div class="liked" draggable="false">
                <span>▲ {post.likes_count}</span>
                <button class="like_hitreg" aria-label="Remove a like from the comment" onclick={handlePostClick}></button>
            </div>
        {:else}
            <div class="notliked" draggable="false">
                <span>▲ {post.likes_count}</span>
                <button class="like_hitreg" aria-label="Like thr post" onclick={handlePostClick}></button>
            </div>
        {/if}
        <dev class="list_text">
            List
            <button class="like_text_hitreg" aria-label="List users who liked the post" onclick={handlePostUsers}></button>
        </dev>
    </div>
{:else if comment}
    <div class="like_counter">
        <dev class="list_text">
            List
            <button class="like_text_hitreg" aria-label="List users who liked the comment" onclick={handleCommentUsers}></button>
        </dev>
        {#if comment.liked}
            <div class="liked" draggable="false">
                <span>▲ {comment.likes_count}</span>
                <button class="like_hitreg" aria-label="Remove a like from the comment" onclick={handleCommentClick}></button>
            </div>
        {:else}
            <div class="notliked" draggable="false">
                <span>▲ {comment.likes_count}</span>
                <button class="like_hitreg" aria-label="Like the comment" onclick={handleCommentClick}></button>
            </div>
        {/if}
    </div>
{:else}
Neither post not comment object were passed to this LikeCounter component. This should never happen
{/if}
