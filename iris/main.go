package main

import (
	"log"
	"runtime"

	"github.com/kataras/iris/v12"
	"github.com/kataras/iris/v12/mvc"
)

type GreetingService struct{}

func (*GreetingService) Hello() string { return "Hello World!" }

type HomeController struct{ Service *GreetingService }

func (c *HomeController) Get() string { return c.Service.Hello() }

func main() {
	app := iris.New()
	controllers := mvc.New(app.Party("/"))
	controllers.Register(&GreetingService{})
	controllers.Handle(&HomeController{})
	log.Printf("%s %s/%s Iris %s GOMAXPROCS=%d", runtime.Version(), runtime.GOOS, runtime.GOARCH, iris.Version, runtime.GOMAXPROCS(0))
	if err := app.Listen("127.0.0.1:3000"); err != nil {
		log.Fatal(err)
	}
}
