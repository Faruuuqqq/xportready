import Workspace from "./workspace";
import Welcome from "./welcome/page";
export default function Home(){return process.env.NEXT_PUBLIC_PORTFOLIO_ONLY==="true"?<Welcome/>:<Workspace/>}
