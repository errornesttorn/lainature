
<script>
    
    // import default_profile_picture from '$lib/assets/default_profile_picture.png';
    import { base } from '$app/paths';

    let { user_handle, username, avatar_url } = $props();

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
    }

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

    .user_handle {
        color: #A9A9A9;
        font-size: 1.1rem;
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

    .thumbnail {
        width: 64px;
        height: 64px;
        border-radius: 50%;
        object-fit: cover;
        user-select: none;
    }

</style>

<div class="profile_container">
    <img class="thumbnail" src={avatar_url} alt='User thumbnail'/>
    
    <div class="profile_text">
        <div class="profile_info">
            <div class="username">
                {username}
                <div class="username_hitreg"></div>
            </div>
            <div class="user_handle">@{user_handle}</div>
        </div>
    </div>
</div>
