
<script>

    import SearchUser from './SearchUser.svelte';
    import { onMount } from 'svelte';
    import { search_users } from '$lib/api';
    import { base } from '$app/paths';

    let { activity_stack, query_init } = $props();

    let error = $state('');
    let users = $state([]);

    onMount(async () => {
        if (query_init) {
            let data = await search_users(query_init);
            
            if (data.error) {
                error = data.error;
                return;
            }

            console.log(data.search_users);
            
            users = [...users, ...data.search_users];
        }
    });

    let query = $state(query_init);

    async function handleSearchButton() {
        if (!query) {
            return;
            activity_stack.push({type: 'search', query_init: null});
        }
        let new_query = (' ' + query).slice(1);
        history.pushState(null, '', base+`/search?q=${new_query}`);
        activity_stack.push({type: 'search', query_init: new_query});
    }

</script>

<div class="h-full flex flex-col overflow-scroll scroll-auto">
    <div class="flex flex-row">
        <textarea rows="1" class="resize-none text-2xl w-full max-w-xl rounded-md border-1 border-gray-500 m-6 p-6" bind:value={query} placeholder="{query_init ? query_init : ''}" onkeypress="{() => {if (window.event.keyCode === 13) handleSearchButton();}}"></textarea>
        <button aria-label="Search" onclick={handleSearchButton}>
            <svg class="h-8/10 aspect-1/1 hover:bg-gray-200 p-5 rounded-md" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path fill="currentColor" d="m11.271 11.978l3.872 3.873a.5.5 0 0 0 .708 0a.5.5 0 0 0 0-.708l-3.565-3.564c2.38-2.747 2.267-6.923-.342-9.532c-2.73-2.73-7.17-2.73-9.898 0s-2.728 7.17 0 9.9a6.96 6.96 0 0 0 4.949 2.05a.5.5 0 0 0 0-1a5.96 5.96 0 0 1-4.242-1.757a6.01 6.01 0 0 1 0-8.486a6.004 6.004 0 0 1 8.484 0a6.01 6.01 0 0 1 0 8.486a.5.5 0 0 0 .034.738"/></svg>
        </button>
    </div>
    {#if error}
        <div class="text-red-500 p-20">{error}</div>
    {:else if !query_init}
        <div class="text-gray-500 p-20">Search a user</div>
    {:else if users.length == 0}
        <div class="text-gray-500 p-20">No users found</div>
    {/if}

    {#each users as user}
        <SearchUser activity_stack={activity_stack} user={user.user} marked_username={user.marked_username} marked_user_handle={user.marked_user_handle} marked_bio={user.marked_bio}/>
    {/each}
</div>
