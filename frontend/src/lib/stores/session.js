// session.js
import { writable } from 'svelte/store';
import { browser } from '$app/environment';

const session = writable(null);
const reason_for_log_out = writable('You need to log in to use Schnappschussjäger');

if (browser) {
  const stored = localStorage.getItem('token');
  session.set(stored);

  session.subscribe((value) => {
    if (value) {
      localStorage.setItem('token', value);
    } else {
      localStorage.removeItem('token');
    }
  });
}

export { session };
export { reason_for_log_out };
