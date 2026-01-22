
<script>
    
    import UserThumbnail from './UserThumbnail.svelte';
    import LikeCounter from './LikeCounter.svelte';
    import { base } from '$app/paths';

    let { activity_stack, comment, comments } = $props();

    function handleUser() {
        history.pushState(null, '', base+`/u/${comment.author.user_handle}`);
        activity_stack.push({type: 'user_posts', user: comment.author});
    }

    function handleDeleteButton() {
        activity_stack.push({type: 'delete_comment', comment: comment, comments: comments});
    }

</script>

<style>
    .profile-container {
        position: relative;
        display: flex;
        flex-direction: row;
        align-items: start;
        padding: 10px;
        gap: 1rem;
        border-style: solid;
        border-color: gainsboro;
        border-width: 1px 0px 0px 0px;
    }

    .profile-text {
        display: flex;
        flex-direction: column;
        align-items: stretch;
    }

    .profile-info {
        display: flex;
        align-items: left;
        gap: 1rem;
    }

    .username {
        font-weight: bold;
        font-size: 1.1rem;
    }

    .username:hover {
        text-decoration: underline;
    }

    .user_handle {
        color: #A9A9A9;
        font-size: 1.1rem;
    }

    .content {
        color: black;
        font-size: 1.05rem;
        width: 100%;
    }

    .like_counter_container {
        position: absolute;
        right: 0;
        padding: 4px;
    }

    .username_hitreg {
        position: absolute;
        top: 0;
        left: 0;
        transform: translate(20%, -5%);
        height: 50px;
        width: 50%;
        background-color: chartreuse;
        opacity: 0.0;
    }

    .delete_button {
        background-color: red;
        color: white;
        width: 80px;
        text-align: center;
        border-radius: 10px;
        user-select: none;
        transition: .1s ease;
        position: absolute;
        right: 0;
        margin: 4px;
    }

    .delete_button:hover {
        background-color: darkred;
        transition: .1s ease;
    }

</style>

<div class="profile-container">

    <UserThumbnail binary_data={comment.author.compressed_picture} class="profile-picture" />
    
    <div class="profile-text">
        <div class="profile-info">
            <button class="username" onclick={handleUser}>
                {comment.author.username}
                <div class="username_hitreg"></div>
            </button>
            <div class="user_handle">@{comment.author.user_handle}</div>
            <div class="like_counter_container"><LikeCounter activity_stack={activity_stack} comment={comment} /></div>
        </div>
        <div class="content">{comment.content}</div>
        {#await activity_stack[0].us}
            <span style="opacity: 0;">This is stupid</span>
        {:then value}
            <div class="flex flex-row justify-start">
                <div style="color: #A9A9A9;">Commented at {comment.timestamp}</div>
                {#if value.user_handle == comment.author.user_handle}
                    
                        <button class="delete_button" onclick={handleDeleteButton}>Delete</button>
                    
                {:else}
                    <span style="opacity: 0; user-select: none;">This is stupid</span>
                {/if}
            </div>
        {:catch}
            TODO: Add error handling here
        {/await}
    </div>

</div>
