# Block data

The [Java 1.21.1 state index](scripts/architect/states-1.21.1.json) groups block names, properties and default states using [misode/mcmeta](https://github.com/misode/mcmeta/blob/1.21.1-summary/blocks/data.json). It uses simplified collision categories based on [PrismarineJS/minecraft-data](https://github.com/PrismarineJS/minecraft-data#license). The basic CPU preview uses procedural materials. Optional enhanced previews read models and textures from a local, original Java 1.21.1 client JAR. No game textures or client files are included.

When explicitly authorized, the resource helper can obtain the original client directly from Mojang using the [official version manifest](https://piston-meta.mojang.com/mc/game/version_manifest_v2.json). Only enable this if you have the right to use Minecraft. Follow the [Minecraft EULA](https://www.minecraft.net/en-us/eula) and [Usage Guidelines](https://www.minecraft.net/en-us/usage-guidelines). Do not redistribute the client, its assets or the local cache.

## PrismarineJS/minecraft-data

MIT License

Copyright (c) PrismarineJS/minecraft-data contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
