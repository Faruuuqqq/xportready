import type {Metadata} from "next";
import PublicDemo from "./public-demo";
export const metadata:Metadata={title:"Interactive demo | XportReady",description:"Browser-only synthetic export review walkthrough."};
export default function DemoPage(){return <PublicDemo/>}
