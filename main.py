from direct.showbase.ShowBase import ShowBase
from panda3d.core import (
    DirectionalLight, AmbientLight, Vec3, WindowProperties,
    CollisionTraverser, CollisionHandlerQueue, CollisionRay,
    CollisionNode, BitMask32, Texture, NodePath, CollisionSphere,CullFaceAttrib,Point3
)
from direct.task import Task
from direct.gui.OnscreenImage import OnscreenImage
import random
class Game(ShowBase):
    def __init__(self):
        super().__init__()

        # --- Load terrain ---
        self.terrain = self.loader.loadModel("map.glb")
        self.terrain.setScale(10)
        self.terrain.setHpr(0, 90, 0)
        self.terrain.setPos(0, 0, 0)
        self.terrain.flattenLight()  # apply transforms
        self.terrain.reparentTo(self.render)
        texture = self.loader.loadTexture("grass.jpg")
        self.terrain.setTexture(texture)
        self.terrain.setCollideMask(BitMask32.bit(1))
        # --- Dummy enemy setup ---                                                 
        self.dummy = self.loader.loadModel("balloon.glb")
        self.dummy.reparentTo(self.render)
        self.dummy.setScale(2)
        self.dummy.setPos(0, 0, -20)
        texture1 = self.loader.loadTexture("Solid_red.png")
        self.dummy.setTexture(texture1)

        # Add a collision sphere to detect bullet hits
        dummy_sphere = CollisionSphere(0, 0, 0, 1.5)
        dummy_node = CollisionNode('dummyCollision')
        dummy_node.addSolid(dummy_sphere)
        dummy_node.setFromCollideMask(BitMask32.allOff())  
        dummy_node.setIntoCollideMask(BitMask32.bit(2))    
        self.dummyC = self.dummy.attachNewNode(dummy_node)
        # --- Multiple dummy enemies ---
        self.dummies = []
        self.spawn_multiple_dummies(count=5)

        # Dummy health
        self.dummy_health = 100

        #Sound
        self.shoot_sound = self.loader.loadSfx("gun_sound.mp3")
        self.shoot_sound.setVolume(0.5) 
        self.pop_sound = self.loader.loadSfx("pop.mp3")
        self.pop_sound.setVolume(0.5)
        # Set a collision mask on the terrain
        self.terrain.setCollideMask(BitMask32.bit(1))

        # --- Camera setup ---
        self.disableMouse()
        self.camLens.setFov(90)
        self.cam.setPos(0, -10, 10)
        self.heading = 0
        self.pitch = 0
        self.mouse_sensitivity = 0.2
        self.speed = 20
        self.height = 2.0 

        # --- Mouse lock ---
        props = WindowProperties()
        props.setCursorHidden(True)
        self.win.requestProperties(props)
        self.center_x = self.win.getXSize() // 2
        self.center_y = self.win.getYSize() // 2
        self.win.movePointer(0, self.center_x, self.center_y)

        # Crosshair
        self.crosshair = OnscreenImage(image="crosshair1.png", scale=0.005, pos=(0, 0, 0), parent=self.aspect2d)

        # --- Keyboard input ---
        self.keys = {"w": False, "s": False, "a": False, "d": False, "space": False}
        for key in self.keys:
            self.accept(key, self.update_key, [key, True])
            self.accept(key + "-up", self.update_key, [key, False])

        # --- Collision setup ---
        self.cTrav = CollisionTraverser()
        self.groundHandler = CollisionHandlerQueue()

        ray = CollisionRay()
        ray.setOrigin(self.cam.getPos())  # Start the ray at the camera's position
        ray.setDirection(0, 0, -1)  # Shoot straight down

        ray_node = CollisionNode('camRay')
        ray_node.addSolid(ray)
        ray_node.setFromCollideMask(BitMask32.bit(1))
        ray_node.setIntoCollideMask(BitMask32.allOff())
        ray_np = self.cam.attachNewNode(ray_node)

        self.cTrav.addCollider(ray_np, self.groundHandler)

        self.camGroundRay = ray  

        # --- Jump variables ---
        self.is_jumping = False
        self.velocity_z = 0  
        self.jump_strength = 15  
        self.gravity = -30  

        # --- Task update ---
        self.taskMgr.add(self.update_camera, "update_camera")

        # --- Shooting setup ---
        self.accept('mouse1', self.shoot)  

        # Projectile list
        self.projectiles = []

        #Reload
        self.ammo = 10            
        self.max_ammo = 10         
        self.is_reloading = False   
        self.reload_time = 2.0      

        self.reload_sound = self.loader.loadSfx("reload.mp3")
        self.reload_sound.setVolume(0.7)
        #skybox
        self.skybox= loader.loadModel("skybox.glb")
        self.skybox.setScale(500)
        self.skybox.reparentTo(render)
        self.skybox.setShaderOff()
        self.skybox.setBin('background', 0)
        self.skybox.setDepthWrite(0)
        self.skybox.setLightOff()
        self.skybox.setHpr(0,0,-90)
         

        # Load and apply skybox texture
        sky_texture = self.loader.loadTexture("sky2.png")
        self.skybox.setTexture(sky_texture)
    

    def get_ground_z(self, x, y):
        """Casts a ray downward at (x, y) to find terrain height (z)."""
        trav = CollisionTraverser()
        ray = CollisionRay(x, y, 1000, 0, 0, -1)
        node = CollisionNode('heightRay')
        node.addSolid(ray)
        node.setFromCollideMask(BitMask32.bit(1))
        node.setIntoCollideMask(BitMask32.allOff())
        np = self.render.attachNewNode(node)

        handler = CollisionHandlerQueue()
        trav.addCollider(np, handler)
        trav.traverse(self.render)

        if handler.getNumEntries() > 0:
            handler.sortEntries()
            hit_point = handler.getEntry(0).getSurfacePoint(self.render)
            z = hit_point.getZ()
        else:
            # Terrain not hit — fallback to a safe height
            print(f"⚠️ No ground detected at ({x:.1f}, {y:.1f}) — using fallback height")
            z = 5.0

        np.removeNode()
        return z



    def spawn_multiple_dummies(self, count=5):
        # Remove existing dummies
        for dummy_data in self.dummies:
            dummy_data["model"].removeNode()
        self.dummies.clear()

        for i in range(count):
            x = random.uniform(-50, 50)
            y = random.uniform(-50, 50)
            z = self.get_ground_z(x, y)
            self.spawn_dummy(i, x, y, z)

    def spawn_dummy(self, index, x, y, z):
        """Create one dummy enemy at (x, y, z) with collision."""
        model = self.loader.loadModel("Balloon3.glb")
        model.reparentTo(self.render)
        model.setScale(2)
        model.setPos(x, y, z + 4)
        texture1 = self.loader.loadTexture("Solid_red.png")
        model.setTexture(texture1)

        # Collision sphere setup
        sphere = CollisionSphere(0, 0, 0, 1.5)
        node = CollisionNode(f'dummyCollision_{index}')
        node.addSolid(sphere)
        node.setFromCollideMask(BitMask32.allOff())
        node.setIntoCollideMask(BitMask32.bit(2))
        cnodepath = model.attachNewNode(node)

        # Store dummy info
        self.dummies.append({
            "model": model,
            "collider": cnodepath,
            "health": 100
        })

        print(f"🧍 Dummy {index} spawned at ({x:.1f}, {y:.1f}, {z:.1f})")


    def update_key(self, key, value):
        self.keys[key] = value
    
    def shoot(self):
        if self.is_reloading:
            print(" Reloading... ")
            return
        if self.ammo <= 0:
            print(" Out of ammo! Reloading...")
            self.reload()
            return
        bullet = self.loader.loadModel("bullet3.glb")
        bullet.reparentTo(self.render)
        bullet.setScale(0.2)
        bullet.setPos(self.cam.getPos())
        bullet.setHpr(self.cam.getHpr())
        bullet_texture = self.loader.loadTexture("orange.png")
        bullet.setTexture(bullet_texture)

        direction = self.cam.getQuat().getForward()
        speed = 300
        
        self.shoot_sound.play()
        self.ammo -= 1
        # --- Bullet collision setup ---
        sphere = CollisionSphere(0, 0, 0, 0.2)
        cnode = CollisionNode('bullet')
        cnode.addSolid(sphere)
        cnode.setFromCollideMask(BitMask32.bit(2))  # can hit dummy
        cnode.setIntoCollideMask(BitMask32.allOff())
        cnodepath = bullet.attachNewNode(cnode)

        # Collision handler for bullet
        handler = CollisionHandlerQueue()
        self.cTrav.addCollider(cnodepath, handler)

        self.projectiles.append({
            "bullet": bullet,
            "speed": speed,
            "direction": direction,
            "collider": cnodepath,
            "handler": handler,
            "lifetime": 3.0
        })

        if self.ammo == 0:
            print("Reloading...")
            self.reload()
    def reload(self):
        if self.is_reloading:
            return  # already reloading

        self.is_reloading = True
        self.reload_sound.play()
        print(" Reloading...")

        # Delay to simulate reload time
        def finish_reload(task):
            self.ammo = self.max_ammo
            self.is_reloading = False
            print(f"✅ Reload complete! Ammo: {self.ammo}/{self.max_ammo}")
            return Task.done

        self.taskMgr.doMethodLater(self.reload_time, finish_reload, "finish_reload")


    def update_camera(self, task):
        dt = globalClock.getDt()
        md = self.win.getPointer(0)
        x = md.getX()
        y = md.getY()

        # --- Mouse look ---
        delta_x = x - self.center_x
        delta_y = y - self.center_y
        self.heading -= delta_x * self.mouse_sensitivity
        self.pitch -= delta_y * self.mouse_sensitivity
        self.pitch = max(-89, min(89, self.pitch))
        self.cam.setHpr(self.heading, self.pitch, 0)
        self.win.movePointer(0, self.center_x, self.center_y)

        # --- Movement ---
        move_vec = Vec3(0, 0, 0)
        if self.keys["w"]: move_vec.y += 1
        if self.keys["s"]: move_vec.y -= 1
        if self.keys["a"]: move_vec.x -= 1
        if self.keys["d"]: move_vec.x += 1

        if move_vec.length() > 0:
            move_vec.normalize()
            move_vec = self.cam.getQuat().xform(move_vec)
            move_vec.setZ(0)
            move_vec.normalize()
            self.cam.setPos(self.cam.getPos() + move_vec * self.speed * dt)

        # --- Jumping mechanics ---
        if self.keys["space"] and not self.is_jumping:  
            self.is_jumping = True
            self.velocity_z = self.jump_strength  

        # Apply gravity (Always apply gravity, even if we're not jumping)
        if self.is_jumping:
            self.velocity_z += self.gravity * dt  

        # --- Ground Collision Check (Always Check) ---
        self.cTrav.traverse(self.render)
        if self.groundHandler.getNumEntries() > 0:
            self.groundHandler.sortEntries()
            point = self.groundHandler.getEntry(0).getSurfacePoint(self.render)

            # Check if we hit the ground
            if self.cam.getZ() <= point.getZ() + self.height:
                self.cam.setZ(point.getZ() + self.height) 
                self.is_jumping = False  
                self.velocity_z = 0  
            else:
                self.is_jumping = True

        # Update camera position
        self.cam.setZ(self.cam.getZ() + self.velocity_z * dt)

        # --- Projectiles ---
        for proj in self.projectiles[:]:
            bullet = proj["bullet"]
            speed = proj["speed"]
            direction = proj["direction"]
            handler = proj["handler"]

            bullet.setPos(bullet.getPos() + direction * speed * dt)
            proj["lifetime"] -= dt

            self.cTrav.traverse(self.render)

            if handler.getNumEntries() > 0:
                handler.sortEntries()
                entry = handler.getEntry(0)
                into_node = entry.getIntoNode()

                # Check if we hit any dummy
                for dummy_data in self.dummies[:]:
                    dummy_name = dummy_data["collider"].node().getName()
                    if into_node.getName() == dummy_name:
                        print(f"💥 Hit {dummy_name}!")
                        dummy_data["health"] -= 25
                        print(f"{dummy_name} health: {dummy_data['health']}")

                        bullet.removeNode()
                        self.projectiles.remove(proj)

                        if dummy_data["health"] <= 0:
                            self.pop_sound.play()
                            print(f"💀 {dummy_name} destroyed!")
                            dummy_data["model"].removeNode()
                            self.dummies.remove(dummy_data)

                            # Respawn new dummy after short delay
                            taskMgr.doMethodLater(
                                2,
                                lambda t, i=len(self.dummies): self.spawn_dummy(i, random.uniform(-50, 50), random.uniform(-50, 50), self.get_ground_z(random.uniform(-50, 50), random.uniform(-50, 50))) or None,
                                f"respawnDummy_{dummy_name}"
                            )

                        break

                    continue

            if proj["lifetime"] <= 0:
                bullet.removeNode()
                self.projectiles.remove(proj)
    
        return Task.cont

game = Game()
game.run()
