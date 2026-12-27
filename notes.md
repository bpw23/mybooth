https://opengameart.org/content/platformer-art-deluxe

http://programarcadegames.com/python_examples/en/sprite_sheets/

http://programarcadegames.com/index.php?lang=en&chapter=example_code_graphic

http://arcade.academy/sample_games.html

https://opensource.com/article/18/7/put-platforms-python-game

https://www.dreamincode.net/forums/topic/400812-walk-through-a-platform-game-made-with-pygame-part-%231/



Screeensaver off:
https://raspberrypi.stackexchange.com/questions/752/how-do-i-prevent-the-screen-from-going-blank

photobooths:
https://github.com/reuterbal/photobooth/blob/master/photobooth/


raspi3 pinning:
https://www.google.com/search?q=raspi+3b+gpio&sxsrf=ACYBGNSTPs8S1ePwrikb4H4rG1OD_y4WNA:1575819245892&tbm=isch&source=iu&ictx=1&fir=QJf1XXodoY1vWM%253A%252CcgesJTd0xzUvYM%252C_&vet=1&usg=AI4_-kTdb63W9lFY5VNsD55yy0iRCFTGzQ&sa=X&ved=2ahUKEwjdo4aTsKbmAhVECewKHXLfBr8Q9QEwCnoECAgQGA#imgrc=QJf1XXodoY1vWM:



<!-- Written by 0612 for the video "Write a Particle System in 30 Minutes!" published on http://youtube.com/lcc0612 
     Video URL: https://www.youtube.com/watch?v=hNtGy6S_hSU -->

<html>
<head>

<SCRIPT>
	// CONSTANTS
	var WINDOW_X_SIZE = 800;
	var WINDOW_Y_SIZE = 600;
	var FRAMERATE = 40;
	
	var PARTICLE_RADIUS = 5;
	var SPAWN_RATE = 5;
	var EMITTER_X = 400;
	var EMITTER_Y = 300;
	
	var GRAVITY_X = 0;
	var GRAVITY_Y = 0;
	var VELOCITY_X_BASE = 0;
	var VELOCITY_X_VARIANCE = 3;
	var VELOCITY_Y_BASE = 0;
	var VELOCITY_Y_VARIANCE = 3;


	// Particle Class Definition
	var Particle = function( xPos, yPos, xVel, yVel ) {
		this.xPosition = xPos;
		this.yPosition = yPos;
		this.xVelocity = xVel;
		this.yVelocity = yVel;
		
		this.dead = false;
	};
	
	Particle.prototype.advance = function() {
		this.xPosition += this.xVelocity;
		this.yPosition += this.yVelocity;
		
		if ( this.xPosition < 0 || this.xPosition > WINDOW_X_SIZE ) {
			this.dead = true;
		}
		if ( this.yPosition < 0 || this.yPosition > WINDOW_Y_SIZE ) {
			this.dead = true;
		}
	};
	
	Particle.prototype.addVelocity = function( xAccl, yAccl ) {
		this.xVelocity += xAccl;
		this.yVelocity += yAccl;
	};
	
	Particle.prototype.isDead = function() {
		return this.dead;
	};
	
	Particle.prototype.draw = function( context ) {
		context.beginPath();
		context.arc( this.xPosition, this.yPosition, PARTICLE_RADIUS, 0, 2*Math.PI );
		context.fill();
	};
	
	
	function main() {
		var particlesList = [];
		setInterval( function() { runMainLogic( particlesList ); }, (1000.0 / FRAMERATE) );
	}
	
	function runMainLogic( particlesList ) {
		spawnLoop( particlesList );
		advanceLoop( particlesList );
		renderLoop( particlesList );
	}
	
	function spawnLoop( particlesList ) {
		for (var i=0; i<SPAWN_RATE; i++) {
			var offsetX = (Math.random() * VELOCITY_X_VARIANCE) - (VELOCITY_X_VARIANCE/2.0);
			var offsetY = (Math.random() * VELOCITY_Y_VARIANCE) - (VELOCITY_Y_VARIANCE/2.0);
			particlesList.push( new Particle(EMITTER_X,EMITTER_Y,VELOCITY_X_BASE+offsetX ,VELOCITY_Y_BASE+offsetY) );
		}
	}
	
	function advanceLoop( particlesList ) {
		for (var i=particlesList.length-1; i>=0; i--) {
			var currentParticle = particlesList[i];
			
			currentParticle.advance();
			currentParticle.addVelocity( GRAVITY_X, GRAVITY_Y );
			
			if (currentParticle.isDead()) {
				particlesList.splice(i,1);
			}
		}
		
	}
	
	function renderLoop( particlesList ) {
		var context = document.getElementById("canvas").getContext("2d");
		context.clearRect( 0,0,WINDOW_X_SIZE,WINDOW_Y_SIZE );
		
		for (var i=0; i<particlesList.length; i++) {
			particlesList[i].draw( context );
		}
	}
	
	
	
</SCRIPT>

</head>

<body bgcolor="#AAA" onload="main()">
	<canvas id="canvas" width=800 height=600 style="background-color:#FFF"></canvas>
</body>
</html>
