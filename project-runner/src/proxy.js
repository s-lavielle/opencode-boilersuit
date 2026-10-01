const net = require("net");

const socketPath = process.argv[2];

if (!socketPath) {
  process.stderr.write("Socket Unix requis\n");
  process.exit(1);
}

const socket = net.createConnection(socketPath);

socket.on("connect", () => {
  process.stdin.pipe(socket);
  socket.pipe(process.stdout);
});

socket.on("error", (error) => {
  process.stderr.write(`Erreur socket : ${error.message}\n`);
  process.exit(1);
});

socket.on("close", () => {
  process.stdin.unpipe(socket);
  process.stdout.end();
});
