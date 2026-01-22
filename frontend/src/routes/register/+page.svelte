
<script>

    import default_profile_picture from '$lib/assets/default_profile_picture.png';
    import { session } from "$lib/stores/session";
    import { register_with_file } from '$lib/api';
    import { register_without_file } from '$lib/api';
    import { base } from '$app/paths';
    import { onMount } from 'svelte';
	import icon_discord from '$lib/assets/discord.png';
	import icon_roblox from '$lib/assets/roblox.png';
	import icon_paypal from '$lib/assets/paypal.png';
    import DiscordUser from './DiscordUser.svelte';

    let { register_source, starting_user_handle, starting_username, starting_bio, starting_avatar_url, encripted_discord_token, encripted_roblox_token, encripted_paypal_token } = $props();
    // register_source = 'discord';
    // register_source can be null, discord, roblox, or paypal
    if (!starting_user_handle) starting_user_handle = '';
    if (!starting_username) starting_username = '';
    if (!starting_bio) starting_bio = '';
    if (!starting_avatar_url) starting_avatar_url = default_profile_picture;
    if (!encripted_discord_token) encripted_discord_token = '';
    if (!encripted_roblox_token) encripted_roblox_token = '';
    if (!encripted_paypal_token) encripted_paypal_token = '';

    let user_handle = $state(starting_user_handle);
    let username = $state(starting_username);
    let password = $state('');
    let bio = $state(starting_bio);
    let error = $state('');

    let profile_picture = $state(starting_avatar_url);
    let fileinput = $state();
    let image;

    const onFileSelected = (e) => {
        image = e.target.files[0];
        let reader = new FileReader();
        reader.readAsDataURL(image);
        reader.onload = e => {
            profile_picture = e.target.result;
        };
    };

    async function handleRegister() {
        if (image) {
            error = await register_with_file(user_handle, username, password, image, bio, encripted_discord_token, encripted_roblox_token, encripted_paypal_token);
        } else {
            error = await register_without_file(user_handle, username, password, bio, encripted_discord_token, encripted_roblox_token, encripted_paypal_token);
        }

    }

    onMount(async () => {
        if (starting_avatar_url) {
            let response = await fetch(starting_avatar_url);
            image = await response.blob();
        }
    });

</script>

<style>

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
        height: 256px;
        width: 256px;
        transition: .1s ease;
    }

    .avatar_container_2:hover .avatar {
        opacity: 0.5;
        transition: .1s ease;
        border-radius: 10%;
    }

</style>

<!-- <h1>Register!</h1>


Put your user_handle here:<br/>
<textarea maxlength="20" bind:value={user_handle} placeholder="user_handle..."></textarea><br/>
Put your usename here:<br/>
<textarea maxlength="29" bind:value={username} placeholder="username..."></textarea><br/>
Put your password here:<br/>
<textarea bind:value={password} placeholder="password..."></textarea><br/>
Optionally set up your bio here:<br/>
<textarea maxlength="249" bind:value={bio} placeholder="bio..."></textarea><br/>
Optionally your profile picture:<br/>
<button class="avatar_container" onclick={()=>{fileinput.click();}}><div class="avatar_container_2">
        <img class="avatar" src="{profile_picture}" alt="Upload"/>
        <div class="overlay">
            <div class="text">Select an image</div>
        </div>
    </div></button>
    <input style="display:none" type="file" accept=".jpg, .jpeg, .png, .webp" onchange={(e)=>onFileSelected(e)} bind:this={fileinput} >
<br/>




{#if $session != null}
	<p>Already logged in. What are you doing here?</p><br/>
{:else}
    <button class="text-green-500" onclick={handleRegister}>
        Register!
    </button>
{/if}

Want to log in?

<a class="text-green-500" href="{base}/login">Log in</a>

{#if error}
    <br/>
    {error}
{/if}
 -->

<div class="flex flex-col items-center">
    <div class="flex flex-col w-full max-w-3xl gap-2 p-8">
        {#if register_source == 'discord'}
            <div class="text-xl self-center">Register with Discord</div>
        {:else if register_source == 'roblox'}
            <div class="text-xl self-center">Register with Roblox</div>
        {:else if register_source == 'paypal'}
            <div class="text-xl self-center">Register with PayPal</div>
        {:else}
            <div class="text-xl self-center">Register</div>
        {/if}
        <div>Put your handle here:</div>
        <input type="text" rows="1" class="resize-none text-base w-full rounded-md border-1 border-gray-500 p-2" maxlength="20" bind:value={user_handle} placeholder="handle..."/>
        <div>Put your username here:</div>
        <input type="text" rows="1" class="resize-none text-base w-full rounded-md border-1 border-gray-500 p-2" maxlength="29" bind:value={username} placeholder="username..."/>
        {#if register_source == 'discord'}
            <div>
                <div>Put your password here (optional):</div>
                <div class="text-xs">This will allow you to log in in case you lose your discord account</div>
            </div>
        {:else if register_source == 'discord'}
            <div>
                <div>Put your password here (optional):</div>
                <div class="text-xs">This will allow you to log in in case you lose your roblox account</div>
            </div>
        {:else if register_source == 'paypal'}
            <div>
                <div>Put your password here (optional):</div>
                <div class="text-xs">This will allow you to log in in case you lose your paypal account</div>
            </div>
        {:else}
            <div>Put your password here:</div>
        {/if}
        <input type="password" rows="1" class="resize-none text-base w-full rounded-md border-1 border-gray-500 p-2" bind:value={password} placeholder="password..."/>
        <div>Put your bio here (optional):</div>
        <input type="text" rows="1" class="resize-none text-base w-full rounded-md border-1 border-gray-500 p-2" maxlength="249" bind:value={bio} placeholder="bio..."/>
        <div>Upload a profile picture (optional):</div>
        <button class="avatar_container" onclick={()=>{fileinput.click();}}><div class="avatar_container_2">
            <img class="avatar" src="{profile_picture}" alt="Upload"/>
            <div class="overlay">
                <div class="text">Select an image</div>
            </div>
        </div></button>
        <input style="display:none" type="file" accept=".jpg, .jpeg, .png, .webp" onchange={(e)=>onFileSelected(e)} bind:this={fileinput} >

        
        {#if register_source == 'discord'}
            <div>A following Discord account will be associated:</div>
            <DiscordUser user_handle={starting_user_handle} username={starting_username} avatar_url={starting_avatar_url}/>
        {:else if register_source == 'roblox'}
            <div>A following Roblox account will be associated:</div>
            <DiscordUser user_handle={starting_user_handle} username={starting_username} avatar_url={starting_avatar_url}/>
        {/if}

        {#if error}
            <div class="text-red-500">Error: {error}</div>
        {/if}

        {#if $session != null}
            <p>Already logged in. What are you doing here?</p>
        {:else}
            <button class="bg-blue-400 hover:bg-blue-300 hover:transition duration-150 rounded-md p-4" onclick={handleRegister}>
                Register
            </button>
        {/if}
        <div class="self-center">or</div>
        <!-- {#if register_source != 'discord'}
            <a class="flex flex-row bg-[#5865F2] hover:bg-[#7983F5] hover:transition duration-150 rounded-md p-4 gap-2" href="https://discord.com/oauth2/authorize?client_id=1395845473641955388&response_type=code&redirect_uri=https%3A%2F%2Fdeloreg.pl%2Flainature%2Fregister%2Fdiscord&scope=identify">
                <img style="width: 24px; height: 24px;" src="{icon_discord}" alt="Discord"/>Register with your Discord account
            </a>
        {/if} -->

        {#if register_source != 'roblox'}
            <a class="flex flex-row bg-gray-300 hover:bg-gray-500 hover:transition duration-150 rounded-md p-4 gap-2" href="https://apis.roblox.com/oauth/v1/authorize?client_id=6359505556705386292&response_type=code&redirect_uri=https%3A%2F%2Fdeloreg.pl%2Flainature%2Fregister%2Froblox&scope=openid%20profile">
                <img style="width: 24px; height: 24px;" src="{icon_roblox}" alt="Discord"/>Register with your Roblox account
            </a>
        {/if}

        {#if register_source != 'paypal'}
            <a class="flex flex-row bg-blue-400 hover:bg-blue-600 hover:transition duration-150 rounded-md p-4 gap-2" href="https://www.paypal.com/connect/?flowEntry=static&client_id=ASdBiwiFJXcx2R_lCrGDKisHvn2TQJ_1jqgPMUKg3hc3J6rvrRjgkqrxXByx4jMC9eUJ53YI8j-CDIIn&response_type=code&redirect_uri=https%3A%2F%2Fdeloreg.pl%2Flainature%2Fregister%2Fpaypal&scope=openid%20profile%20https%3A%2F%2Furi.paypal.com%2Fservices%2Fpaypalattributes">
                <img style="width: 24px; height: 24px;" src="{icon_paypal}" alt="Discord"/>Register with your PayPal account
            </a>
        {/if}
        
        <div>Already have an account? <a class="text-blue-500" href="{base}/login">Log in here</a></div>
        
        <div class="flex flex-row self-center items-center gap-1 text-gray-400 text-sm"> <a target="_blank" href="{base}/privacy">Privacy Policy</a> • <a target="_blank" href="{base}/terms">Terms of service</a> </div>

    </div>
</div>
