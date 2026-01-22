
<script>
    import UserThumbnail from './UserThumbnail.svelte';
    import { base } from '$app/paths';

    let { activity_stack, user, marked_username, marked_user_handle, marked_bio } = $props();

    function handleUser() {
        history.pushState(null, '', base+`/u/${user.user_handle}`);
        activity_stack.push({type: 'user_posts', user: user});
    }

</script>

<style>
    .profile_container {
        position: relative;
        display: flex;
        flex-direction: row;
        align-items: start;
        padding: 10px;
        gap: 1rem;
        zoom: 1.5;
    }

    @media (max-width: 500px) { .profile_container {
        zoom: 1.0;
    }}

    .profile_text {
        display: flex;
        flex-direction: column;
    }

    .profile_info {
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

    .bio {
        color: #696969;
        font-size: 0.95rem;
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

</style>

<div class="profile_container">
    <UserThumbnail binary_data={user.compressed_picture} class="profile_picture" />
    
    <div class="profile_text">
        <div class="profile_info">
            <button class="username" onclick={handleUser}>
                {@html marked_username ? marked_username : user.username}
                <div class="username_hitreg"></div>
            </button>
            <div class="user_handle">@{@html marked_user_handle ? marked_user_handle : user.user_handle}</div>
        </div>
        <div class="bio">{@html marked_bio ? marked_bio : user.bio}</div>
    </div>
</div>
