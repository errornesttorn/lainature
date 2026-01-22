
<script>

    import placeholder from '$lib/assets/placeholder.png';
    import { post_create } from '$lib/api';
    import { user_get } from '$lib/api';
    import { base } from '$app/paths';

    const { activity_stack } = $props();

    let avatar = $state(placeholder);
    let fileinput = $state();
    let caption = $state('');
    let image;

    const onFileSelected = (e) => {
        image = e.target.files[0];
        let reader = new FileReader();
        reader.readAsDataURL(image);
        reader.onload = e => {
            avatar = e.target.result
        };
    };

    async function handleCreatePost() {
        const post = await post_create(image, caption);
        if (post.error) {
            activity_stack.push({type: 'error', error: post.error});
            return;
        }
        // last is the new_post activity, second to last is our target
        let last_background_layer = {type: activity_stack[activity_stack.length - 2].type};
        if (last_background_layer.type == 'user_posts') {
            last_background_layer.user = await user_get(activity_stack[activity_stack.length - 2].user.user_handle);
        }
        activity_stack.pop();
        history.pushState(null, '', base+`/p/${post.post_handle}`);
        activity_stack.push(last_background_layer);
        activity_stack.push({type: 'post', post: post});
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
    }

    @media (orientation: landscape) {
        .post {
            /* display: flex;
            flex-direction: row; */
            aspect-ratio: 1.7 / 1;
            height: 80%;
        }
    }

    .avatar_container {
        display: flex;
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
        height: 500px;
        width: 500px;
        transition: .1s ease;
    }

    .avatar_container_2:hover .avatar {
        opacity: 0.5;
        transition: .1s ease;
        border-radius: 10%;
    }

</style>

<div class="post">
    <h1>Upload Image</h1>

    <button class="avatar_container" onclick={()=>{fileinput.click();}}><div class="avatar_container_2">
        <img class="avatar" src="{avatar}" alt="Upload"/>
        <div class="overlay">
            <div class="text">Select an image</div>
        </div>
    </div></button>
    <input style="display:none" type="file" accept=".jpg, .jpeg, .png, .webp" onchange={(e)=>onFileSelected(e)} bind:this={fileinput} >
    <textarea class="resize-none text-md grow rounded-md border-1 border-gray-500 m-2 p-2" bind:value={caption}></textarea>
    <button class="p-6 hover:bg-gray-200 rounded-md" aria-label="Upload" onclick={handleCreatePost}>Create a post</button>

</div>
